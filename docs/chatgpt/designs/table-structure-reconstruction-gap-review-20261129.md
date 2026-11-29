# Table Structure Reconstruction — Original Design Gap Review

**Date:** 2026-11-29  
**Repository:** `balajit/learning_platform`  
**Branch:** `feat/pdf-extraction-integrity-reconstruction`  
**Reviewed revision:** `a9d2d2a1414cd9572b08f5db358d9bfed1f24e12`  
**Design basis:** User-supplied *Implementation design: table structure reconstruction in `learning_platform`* (11 sections, T01–T24 fixture matrix)  
**Review type:** Source and evidence-document review; no tests were executed during this review.

## 1. Executive disposition

The original design is substantially represented in the current implementation for the owner-approved, qualified table scope. The repository has retained its existing lattice, matrixed, inferred-grid, row-only, `Block`, and `MatrixedGroup` foundations; added a shared topology/evidence contract; introduced structural and ownership validation; added bounded inference/resource controls; and documented a P4 fixture/benchmark qualification.

However, **the original design is not fully implemented end-to-end**. The prior `docs/reviews/table-design-ledger-reconciliation-20261129.md` correctly scopes its `READY` conclusion to the owner-approved qualified scope, but that statement must not be read as proof that every capability and definition-of-done item in the supplied design is complete.

This review records the remaining gaps without reopening completed P3/P4 work, the accepted R0 baseline interpretation, or the R1–R4 remediation. It does not authorize implementation.

## 2. Implemented and evidenced capabilities

The following original-design decisions are materially present:

- Existing detector and pipeline boundaries are retained. The implementation did not introduce duplicate `table_evidence.py`, `table_structure.py`, or `table_reconcile.py` modules or a competing canonical table hierarchy.
- Lattice, matrixed/open-grid, inferred-grid, and row-only paths remain distinct. `grid.py` retains page-layout geometry responsibility.
- `BoundaryEvidence`, `TableCandidateEvidence`, `TableTopology`, physical/logical cells, explicit outcomes, and source/ownership contracts provide a shared internal representation.
- Topology validation covers grid bounds, cell spans/overlaps, physical/logical dispositions, source assignments, and unresolved states. Canonical emission fails closed for non-success topology outcomes.
- Existing `Block`/`MatrixedGroup` and canonical emission contracts remain the compatibility boundary.
- Borderless/inferred slot generation, empty-cell handling, wrapped-text input preservation, aligned-prose rejection, deterministic termination, and resource refusal have focused synthetic coverage.
- Table-specific row/column/occupancy/candidate/iteration/pairwise bounds and non-finite-geometry refusal are documented. `gap_mids_filtered()` was optimized using sorted center indexes and binary-search selection; the recorded reference/optimized output-equivalence check reports `True` and a 71.2% median-time reduction for its 250-row/2,000-box fixture.
- The P4 matrix maps T01–T18 and T23–T24 to existing test suites. T19/T20 are explicit owner-approved unsupported outcomes; T21/T22 remain proposal/non-success rather than fabricated canonical tables.

Primary evidence: `docs/reviews/pdf-extraction-p3-table-reconciliation-20261129.md`, `docs/reviews/pdf-extraction-p4-table-qualification-20261129.md`, `verification/fixtures/phase4/p4_table_fixture_matrix_20261129.md`, `verification/fixtures/phase4/p4_inferred_grid_equivalence_20261129.md`, and `docs/reviews/table-phase2-contract-closure-20261129.md`.

## 3. Remaining functionality and qualification gaps

| ID | Priority | Original-design requirement | Current evidence and gap | Required closure evidence |
|---|---|---|---|---|
| TDR-01 | P1 | Stage C must reconcile evidence from independent lattice, matrixed, and implicit detectors: agreement may be accepted; hybrid evidence may complete a partial grid; disagreement remains unresolved. | `reconcile_table_candidates()` treats more than one candidate as unresolved. The production `reconcile_attached()` path currently supplies a singleton candidate; discovery observations are recorded individually. A candidate can carry multiple methods/evidence records, but this review did not find production aggregation of distinct detector observations for the same table. The current seam therefore validates a candidate; it does not demonstrate the original cross-detector evidence-fusion behavior. | Add a production-path fixture with distinct candidates for the same region: agreeing evidence combines; horizontal-lattice plus text-column evidence yields a hybrid; conflicting dimensions/geometry remain unresolved. Assert the exact combined methods, boundaries, source refs, and canonical topology. If multi-candidate fusion is intentionally not supported, amend the design and mark it explicitly unsupported rather than implying it is implemented. |
| TDR-02 | P1 | A fully borderless table must be accepted only when independent row and column evidence exists, and must pass through the normal production pipeline. | `infer_slots()` has a synthetic borderless three-column test, and the topology unit suite has a synthetic hybrid-candidate test. Those establish inference/reconciliation primitives, not the full `capture → segment → detect → resolve → topology → emit → completeness` path for a pure borderless table. The earlier remediation progress document also records borderless proposal promotion/reconciliation as open; the later design-ledger reconciliation continues to classify shaded/no-stroke proposals as proposal/unverified. | Add a real or deterministically generated PyMuPDF page fixture with no stroked borders. Prove independent row and column evidence, source assignment, one accepted topology, canonical output, and completeness accounting. Keep aligned prose/list false-positive controls in the same integration selection. |
| TDR-03 | P1 | Visual text lines must be distinguished from logical rows; wrapped continuation lines must remain in one cell and must not create phantom logical rows. | The P4 matrix maps T09 to `test_adversarial_table_shapes_preserve_assignment[wrapped-description-...]`. That test feeds three visual rows to `infer_slots()` and asserts column count and payload assignment; it does not assert one logical data row, continuation-to-origin linkage, or absence of phantom rows. It therefore does not prove the original T09 acceptance condition. | Add a table-level fixture with a multi-line description and single quantity/price row. Assert logical row count, source-to-cell mapping, concatenated description content, empty continuation positions, and no phantom rows after topology construction and canonical emission. |
| TDR-04 | P1 / deferred | Every source atom must have one final representation across table ownership and ordinary document flow; rejected/unclaimed table content must return to ordinary flow exactly once. | Table-scope ownership and flow contracts exist. However, `docs/reviews/table-design-ledger-reconciliation-20261129.md` explicitly defers the document-wide F-42–F45 replay and exactly-once ordinary-flow corpus. The current validator can check cardinality among supplied flow records; that is not by itself proof that the complete document source-atom universe has been partitioned. | Add a document-wide source-atom inventory and an end-to-end corpus spanning accepted tables, rejected candidates, unclaimed text, extraction failures, and multiple tables. Prove one and only one final table/ordinary-flow/unresolved/failure disposition per source atom through canonical emission. Keep this deferred until separately authorized; do not mark it closed from table-local tests. |
| TDR-05 | P2 | Confidence must be represented independently for region, row, column, occupancy, and span dimensions; content conservation is a hard invariant, not an averaged confidence score. | `BoundaryEvidence` and `LogicalTableCell` carry local scalar confidence values, but `TableCandidateEvidence`/`TableTopology` do not expose the proposed dimension-specific confidence vector (`region_confidence`, `row_confidence`, `column_confidence`, `occupancy_confidence`, `span_confidence`, `content_conservation`). Content/ownership validation exists separately. | Decide whether dimension-specific confidence is required operationally. If yes, add a typed diagnostic record with independently computed dimensions and missing-evidence semantics; do not average detector scores. Keep content conservation as a pass/fail invariant. If not, amend the original design to state that evidence/outcome findings replace the proposed confidence vector. |
| TDR-06 | P2 | Candidate-region limits must bound candidate discovery, not only later reconstruction/attachment. | Candidate-budget refusal exists at topology attachment. The residual-gap implementation ledger explicitly records `max_table_candidates` as post-discovery. Thus the current limit bounds downstream reconciliation/attachment work, not necessarily the provider's discovery/materialization work or peak candidate memory. | Classify the existing limit as a post-discovery bound. If a true admission limit is required, bound enumeration at the discovery owner where possible and test that excess candidates are not materialized/retained. Do not claim pre-discovery admission without provider-call evidence. |
| TDR-07 | P2 | The fixture matrix must prove the precise behavior, not merely mention a test module. | T09 is mapped to a test that does not assert logical-row continuation. T03 (vertical-rules-only) and T18 (rotated table) are mapped at module level rather than to exact test nodes and assertions in the P4 matrix. The design's exact acceptance conditions are therefore not fully traceable from the matrix alone. | Replace module-level references with exact test node IDs and state the assertions proving vertical-only row inference and rotated-table coordinates or explicit degradation. Correct the T09 mapping after its logical-row test exists. |
| TDR-08 | P2 / accepted limitation | The proposed property-based invariant suite should exercise random boundaries, missing cells, spans, text overlap, and determinism. | P4 deliberately used deterministic parameterized pytest cases instead of adding Hypothesis, because Hypothesis is not an existing dependency. This is a documented dependency deferral, not equivalent evidence of broad randomized coverage. | Keep the current deterministic tests. Obtain an owner decision on whether to add Hypothesis or maintain a deterministic generated-case strategy with a documented input-space/seed strategy and coverage rationale. |
| TDR-09 | Deferred / unsupported | Nested, cross-page, shaded, and scanned-image-only tables should either be reconstructed or return an explicit non-success result. | The current design reconciliation documents nested and cross-page tables as owner-approved unsupported. Shaded/no-stroke and scanned image-only tables remain proposal/unverified or bounded non-success. These are not successful table-extraction capabilities. | Preserve explicit `unsupported`/`unverified`/degraded outcomes. Promote any of these capabilities only through a separate approved design, fixtures, and qualification gate. |
| TDR-10 | P2 / qualification | Complexity and resource targets should be validated beyond one representative synthetic input. | The `gap_mids_filtered()` before/after equivalence evidence is useful and repeatable for one 250-row/2,000-box workload. The reviewed evidence does not establish scaling curves or peak-memory behavior across increasing rows, columns, candidates, and dense overlap patterns. | Add a small deterministic scaling matrix and peak-memory measurement if performance qualification requires it. Retain the existing equivalence result as a valid bounded benchmark, not a general complexity proof. |

## 4. Original design section crosswalk

| Original design section | Disposition at reviewed revision |
|---|---|
| 1. Existing foundation and detector boundaries | Implemented for qualified scope. Existing package boundaries are retained. |
| 2. Target architecture/package boundaries | Implemented by extending existing topology contracts; proposed duplicate modules were correctly not introduced. |
| 3. Existing recognition paths | Existing lattice, matrixed, inferred-grid, row-only, and rebuild paths remain. Cross-strategy evidence fusion is still open (TDR-01). |
| 4. Three-stage algorithm | Stage A evidence is present; Stage B topology/occupancy/span validation is substantially present, but logical wrapped-row proof remains open (TDR-03); Stage C multi-detector agreement/hybrid fusion remains open (TDR-01/TDR-02). |
| 5. Data structures/contracts | Physical/logical topology and ownership contracts are present. Proposed dimension-specific confidence remains a decision/gap (TDR-05). |
| 6. Complexity/resource constraints | Inferred-grid optimization and deterministic resource limits are present. Candidate admission is post-discovery and scale/memory evidence is limited (TDR-06/TDR-10). |
| 7. Adversarial fixtures | Supported fixture classes are mapped in P4. T09 does not prove its stated logical-row behavior; T03/T18 traceability should be made exact. Nested/cross-page and shaded/scanned remain explicit non-success scopes. |
| 8. Integration sequence | Shared topology attachment and canonical emission are integrated. Pure borderless production-path proof and document-wide source-flow accounting remain open (TDR-02/TDR-04). |
| 9. Definition of done | Met only for the owner-approved qualified scope, not for every proposed capability in the original design. |
| 10. Final architectural decisions | Existing detector responsibilities and canonical contracts are preserved. |
| 11. Initial inventory request | Completed according to the P3/P4 inventory and review artifacts. |

## 5. Documentation reconciliation

- `docs/reviews/table-design-ledger-reconciliation-20261129.md` remains valid as a record of the earlier scoped reconciliation, but its `READY` result is limited to the owner-approved qualified scope. It must not be interpreted as closure of TDR-01 through TDR-10.
- `docs/reviews/pdf-extraction-p3-table-reconciliation-20261129.md` records P3 contract closure and explicitly leaves P4 qualification separate.
- `docs/reviews/pdf-extraction-p4-table-qualification-20261129.md` records the P4 bounded fixture/resource gate. It does not claim nested/cross-page, shaded/scanned, or Hypothesis-based coverage.
- `docs/reviews/table-equation-remediation-progress.md` is an earlier interim checkpoint with `NOT READY` and partial gates. Later P3/P4 evidence supersedes it for table-contract/resource scope; retain it as historical evidence rather than treating its older status as current.
- The R1–R4 remediation at `a9d2d2a` is a separate extraction-integrity closure. These table-design deltas do not reopen RV-01–RV-06 or the accepted R0 failure-set interpretation.

## 6. Recommended next order

1. **TDR-01:** establish whether the product requires actual multi-detector evidence fusion. If yes, implement grouping/combination for same-region candidates and conflict refusal.
2. **TDR-02 and TDR-03:** qualify pure borderless production output and logical wrapped-row semantics with end-to-end fixtures.
3. **TDR-04:** keep document-wide exactly-once flow accounting deferred until separately authorized; then use a document-level source-atom inventory rather than table-local counts.
4. **TDR-05 and TDR-06:** obtain owner decisions on confidence dimensions and true pre-discovery candidate admission.
5. **TDR-07/TDR-10:** repair fixture traceability and decide whether broader randomized/scaling qualification is warranted.
6. Preserve TDR-08/TDR-09 as explicit dependency/scope decisions; do not silently promote unsupported cases.

## 7. Authorization boundary

This is a design-to-implementation gap review and documentation delta only. It does not authorize source changes, new dependencies, detector-threshold changes, fixture/pin changes, schema migrations, Docling integration, nested/multi-page support, or broader R5 qualification. Existing P3/P4 and R1–R4 results remain intact within their recorded scopes.
