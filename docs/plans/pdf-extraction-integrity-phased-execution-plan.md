# PDF Extraction Integrity — Phased Execution Plan

## Status and authorization

- **Handoff authority:** `docs/plans/pdf-extraction-integrity-and-reconstruction-report.md`, “Owner Decision and Luna Implementation Handoff (2026-11-29)”.
- **Starting revision:** `37f8d74c9da8c1eccde6601a41d67f09bebf2ddc`.
- **Approved baseline exception:** The exact 38 failing test node IDs represented by `verification/fixtures/phase4/full_suite_after.txt`, once extracted into an immutable classification artifact. This approval does not cover the separate 40-failure Phase 6 snapshot, the 17 semantic discrepancies, or future failures.
- **Readiness:** `READY` within the documented scope after reproducible evidence and owner approval of bounded residual limitations.
- **Version-control boundary:** Changes may be implemented locally, but commit/push requires separate authorization.

## Execution rules

1. Preserve historical qualification artifacts; add dated evidence rather than overwriting them.
2. Never weaken, delete, skip, or rewrite tests or expected outputs to conceal drift.
3. Classify every test result by node ID against the immutable approved 38-failure set; failures outside that set are regressions until explained.
4. For each work package, record changed files/functions, invariant established, focused tests and results, remaining limitations, and the gate decision.
5. Keep existing detector acceptance, PyMuPDF authority, native merge semantics, and compatibility projections until their migration gates pass.
6. Do not commit or push without separate owner authorization.

## Dependency graph

```mermaid
flowchart TD
    BASE[Approved 38-node baseline classification] --> P0[P0 Completeness certification]
    P0 --> P1T[P1 Table topology authority]
    P0 --> P1M[P1 Mathematical structure and integration]
    P0 --> P2[P2 Resource enforcement and qualification]
    P1T --> P2
    P1M --> P2
    P2 --> READY[Owner readiness decision]
```

P0 is the first execution gate. P1 work packages may proceed after P0 establishes the current evidence boundary, but each remains independently gated. P2 consumes the integrated behavior from P0/P1 and cannot be declared complete from unit-model tests alone.

## Todo register

### BASE — Immutable baseline classification

- [x] Parse `verification/fixtures/phase4/full_suite_after.txt` without modifying it.
- [x] Extract the current run's failing test node IDs into `verification/fixtures/phase4/full_suite_closure_20261129_classification.md`.
- [x] Record that the historical artifact lacks complete node IDs; run a new report-format baseline and label it as a new run.
- [x] Record revision, command, result, duration, warning state, and preserved-artifact SHA-256.
- [x] Define comparison output that reports approved baseline failures separately from new failures.

**Dependencies:** None. **Gate:** The approved 38-node set is immutable and comparison-ready.

### P0 — Completeness certification

- [x] Inventory every `verify_completeness` caller and classify certification boundaries.
- [x] Trace `_archive_binding`, archive construction, archive identity, archive assets, and evidence digest validation.
- [x] Enforce that `COMPLETE`/`COMPLETE_WITH_WARNINGS` cannot be returned without the required archive and validated archive evidence/assets.
- [x] Trace native capture, page coverage, extraction failures, OCR regions, images/assets, normalization, topology/structural reconstruction, canonical nodes, and emission failures into accounting through focused fixtures and the production attach seam.
- [x] Verify canonical source references include document and page checks; transformation references continue to resolve through the archive index.
- [x] Add focused tests for missing archive and manifest digest mismatch; existing tests cover missing pages, failed coverage, unresolved references, and node validation failure.
- [x] Preserve legitimate many-to-one and one-to-many mappings; reject only invalid or missing relationships.
- [x] Produce the final P0 evidence record with implemented, focused-tested, end-to-end seam-tested, and not-yet-verified classifications.

**Dependencies:** BASE. **Gate:** Completeness certification is fail-closed and all required evidence paths are accounted for. **Status:** CERTIFIED by owner after final native-corpus evidence review.

### P1-T — Table topology authority

- [ ] Trace lattice and inferred-grid paths from capture/segmentation through resolution, topology attachment, projection, emission, and completeness.
- [ ] Add/adapt source-linked evidence envelopes without changing existing detector acceptance.
- [ ] Route canonical projection through validated logical topology while retaining legacy fields only as derived compatibility views.
- [ ] Preserve physical observations, source references, geometry, explicit empty/missing/failure distinctions, merge origins, provenance, inference method/version, and ambiguity.
- [ ] Docling adapter normalization — **Deferred by owner from active P1 scope; schedule as a later adapter-specific work package.**
- [ ] Add focused coverage for partial colspan, rowspan, combined spans, adjacent merges, multi-level headers, empty merged cells, and conflicting geometry.
- [x] Emit explicit unsupported/unresolved outcomes for nested or multi-page cases not yet qualified.
- [x] Record owner acceptance of nested/multi-page unsupported outcomes as a bounded P1 limitation.
- [x] Add canonical emission failure injection proving invalid attached topology cannot fall back to legacy grids.
- [x] Produce a topology authority evidence report and update readiness only through evidence.

**Dependencies:** P0; Phase 2 owner decisions OD2–OD32. **Gate:** Both lattice and inferred-grid paths use validated topology before canonical success.

### P1-M — Mathematical structure and integration

- [x] Inventory parser node kinds against the required expression types in `docs/review_112826.md`; see `docs/reviews/pdf-extraction-p1m-inventory-20261129.md`.
- [x] Add the first structural-model slice for rectangular matrices and determinants with deterministic serialization/rendering and child-shape validation.
- [x] Add bounded integral, summation, product, and limit nodes with body/bound validation and deterministic projection.
- [x] Add cases/system pair nodes with relationship validation and deterministic projection.
- [x] Add multiline alignment pairs and optional equation-number projection with deterministic structural validation.
- [x] Add minimum-child structural validation for existing math node relationships.
- [x] Extend reconstruction annotation across structural container children and preserve token/source/bbox ownership.
- [x] Add bounded explicit matrix-literal recognition with separator-token conservation.
- [x] Verify the explicit matrix-literal reconstruction through the existing emitter and metadata paths.
- [x] Fail closed on malformed structural nodes with explicit preserved-unresolved diagnostics.
- [x] Validate structural child constraints across legacy and newly added math node kinds.
- [ ] Prioritize missing matrices/determinants, integrals/summations/products/limits, piecewise/cases/systems, multiline alignment, and equation numbering.
- [x] Define and enforce child constraints for numerator/denominator, integrand/limits, matrix rows/cells, and condition/expression pairs.
- [x] Preserve token ownership, geometry, references, transformations, synthetic-token lineage, and inference diagnostics through split/fusion/nesting.
- [x] Integrate one reconstruction result into block equations, inline math, and table-cell equations.
- [x] Keep LaTeX as a deterministic projection; preserve fallback text and explicit unsupported/partial/error outcomes.
- [x] Add structural/provenance tests beyond nonempty-LaTeX checks.
- [x] Produce a mathematical integration evidence report.

**Dependencies:** P0; existing math foundations; no parallel canonical pipeline. **Gate:** Required structures are integrated into all declared emission paths with source ownership preserved.

### P2 — Resource enforcement and qualification

- [x] Verify all declared limits at their actual admission boundaries, especially image bytes, OCR refusal, and math recursion depth.
- [x] Add below-limit, exact-limit, and over-limit tests with typed observed/configured values.
- [x] Complete failure injection and repeated-run determinism across PDF-to-canonical paths.
- [x] Reconcile the Phase 4 source-PDF statement with the Phase 6 named fixture and SHA-256.
- [x] Produce independent canonical render evidence for visual comparison.
- [x] Measure per-stage time and memory on named representative fixtures.
- [x] Compare the complete test result against the immutable approved 38-node baseline and classify all additional failures.
- [x] Produce the final qualification report; retain `NOT READY` until owner approval is recorded.

**Dependencies:** P0, P1-T, P1-M. **Gate:** Resource behavior, determinism, source fidelity, visual comparison, and regression classification are independently reproducible.

## Current execution slice

The current implementation slice is **P2 certified and overall readiness is `READY` within the documented scope**. P0 is owner-certified, P1 is owner-approved within its bounded scope, and the dated P2 evidence artifacts are linked from `docs/reviews/pdf-extraction-p2-qualification-20261129.md` and `docs/reviews/pdf-extraction-p2-final-20261129.md`.
