# Table Design and Ledger Reconciliation — 2026-11-29

## Decision

The attached table design is implemented for the owner-approved qualified scope. Residual work is explicitly classified as low-priority deferred verification or unsupported scope; no residual item is silently treated as complete.

## Design-section reconciliation

| Design section | Result | Evidence or disposition |
|---|---|---|
| 1. Existing foundation and detector boundaries | Closed | Existing lattice, matrixed, inferred-grid, row-only, and page-grid responsibilities were retained. |
| 2. Package boundaries | Closed by decision | Existing topology boundary was extended; duplicate `table_evidence.py`, `table_structure.py`, and `table_reconcile.py` modules were not introduced. |
| 3. Existing recognition paths | Closed for qualified scope | Native, compatibility, matrixed, lined-field, row-only, and normalized alignment observations now have shared candidate/topology contracts. |
| 4. Three-stage evidence/reconstruction/reconciliation algorithm | Closed for qualified scope | Immutable evidence, candidate reconciliation, occupancy validation, source ownership, total outcomes, and fail-closed emission are implemented. |
| 5. Data structures/contracts | Closed for qualified scope | `BoundaryEvidence`, `TableCandidateEvidence`, `TableTopology`, scope-qualified mappings, coverage, flow, ownership lineage, required evidence, and contract outcomes are implemented. |
| 6. Complexity/resource constraints | Closed for qualified scope | Table-specific limits, preflight refusal, bounded subdivision, pairwise budgets, and inferred-grid binary-search optimization are implemented and measured. |
| 7. Adversarial fixtures/property tests | Qualified with explicit residuals | `p4_table_fixture_matrix_20261129.md` maps supported classes and dispositions. Nested/cross-page cases remain owner-approved unsupported; shaded/scanned cases remain proposal/non-success coverage and are deferred. Hypothesis remains deferred; deterministic pytest invariants are used. |
| 8. Integration sequence | Closed through P4 for qualified scope | P3 reconciliation and P4 qualification reports record the implementation and regression gates. |
| 9. Definition of done | Closed for qualified scope | Ownership, conservation, deterministic termination, canonical validation, resource bounds, ambiguity, and regression classification are evidenced. Full document-wide F-42–F45 replay remains deferred. |
| 10. Final architectural decisions | Closed | Existing detectors and internal contracts remain authoritative; unsupported scope is explicit; no duplicate canonical hierarchy was introduced. |
| 11. Initial inventory request | Closed | The table-related inventory and implementation audit preceded the P3/P4 changes. |

## Ledger status after reconciliation

### Implemented

- P0, P1-T, P1-M, P2, P3, and P4 qualified-scope entries.
- Source-linked topology, canonical topology projection, contract outcomes, resource guardrails, candidate reconciliation, fixture matrix, and optimization equivalence evidence.
- Phase 2 contract records and production topology validation.

### Deferred by owner direction or accepted limitation

- Docling adapter normalization.
- Nested and multi-page topology reconstruction.
- Shaded and scanned image-only table promotion beyond explicit proposal/non-success behavior.
- Hypothesis dependency adoption.
- Exhaustive document-wide F-42–F45 flow corpus, dual-runner equivalence, and broader adversarial replay.

### Still tracked as low-priority planned work

- Independent verification of F-23–F45 closure vectors and document-wide exactly-once ordinary-flow accounting.
- Remaining older geometry, OCR-source, alternate-source, and fixture-regression investigations unrelated to the approved P3/P4 table scope.

## Readiness

Current readiness remains `READY` within the owner-approved documented scope. This reconciliation does not reopen P0–P4 approval, change the immutable 38-failure baseline, or convert unsupported/deferred behavior into successful extraction.

## Follow-up reconciliation — original design TDR-01–TDR-10 — 2026-11-29

The owner subsequently authorized the bounded original-design follow-up. The current implementation now verifies cross-detector fusion, real-PDF borderless production, logical wrapped-row continuation, document source-atom flow validation, dimension-specific confidence, application-controlled candidate admission, exact critical fixture traceability, the deterministic property-testing decision, explicit unsupported outcomes, and scaling/peak-allocation evidence. The exact atomic inventory and dispositions are recorded in section 8/9 of `docs/chatgpt/designs/table-structure-reconstruction-gap-review-20261129.md`.

The earlier `READY` decision remains a historical scoped decision; this follow-up does not reinterpret it as evidence that the full original design was previously complete. The follow-up also does not promote nested, cross-page, shaded/no-stroke, or scanned-image-only cases, and it does not authorize R5.
