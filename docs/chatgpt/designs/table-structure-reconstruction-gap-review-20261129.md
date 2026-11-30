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

## 8. Authorized follow-up execution inventory — 2026-11-29

Owner authorization in the implementation prompt supersedes the earlier review-only boundary for this bounded follow-up. The inventory below is the live completion ledger; each item remains `IN_PROGRESS` until implementation and its required production-path/evidence checks are executed.

| ID | Provenance | Atomic acceptance scope | Dependency | Status | Evidence target |
|---|---|---|---|---|---|
| TDR-01-A | ORIGINAL_REQUIREMENT | Group same-region observations by source/page/geometry/configuration/strategy identity. | None | VERIFIED | topology fusion tests and production path |
| TDR-01-B | ORIGINAL_REQUIREMENT | Accept agreement, construct hybrid evidence, refuse conflicts, preserve deterministic lineage and deduplicate atoms. | TDR-01-A | VERIFIED | topology and real-PDF tests |
| TDR-02-A | ORIGINAL_REQUIREMENT | Accept a borderless real PDF only with independent row and column evidence. | TDR-01 | VERIFIED | generated PDF integration |
| TDR-02-B | ORIGINAL_REQUIREMENT | Preserve empty/multiline cells, source ownership, canonical output, completeness, and false-positive refusals. | TDR-02-A | VERIFIED | production pipeline tests |
| TDR-03-A | ORIGINAL_REQUIREMENT | Distinguish visual lines, physical cells, logical cells, and logical rows. | TDR-02 | VERIFIED | wrapped-row topology test |
| TDR-03-B | ORIGINAL_REQUIREMENT | Preserve continuation origin, text, quantity/price association, and no phantom rows through emission. | TDR-03-A | VERIFIED | T09 evidence |
| TDR-04-A | ORIGINAL_REQUIREMENT | Establish authoritative document source-atom inventory and typed final dispositions. | TDR-01–03 | VERIFIED | document accounting contract |
| TDR-04-B | ORIGINAL_REQUIREMENT | Prove exactly-once partition and adversarial mutation rejection through persistence/reload. | TDR-04-A | VERIFIED | document accounting tests |
| TDR-05-A | ORIGINAL_REQUIREMENT | Add independent typed region/row/column/occupancy/span confidence with unavailable semantics and provenance. | TDR-01 | VERIFIED | serialized confidence tests |
| TDR-05-B | DERIVED_REQUIREMENT | Keep content conservation hard and independent from confidence. | TDR-04 | VERIFIED | validation tests |
| TDR-06-A | ORIGINAL_REQUIREMENT | Bound the first application-controlled candidate enumeration/retention boundary and classify provider-internal work honestly. | None | VERIFIED | discovery budget tests |
| TDR-06-B | ORIGINAL_REQUIREMENT | Refuse deterministically without partial canonical output and preserve provider/resource distinction. | TDR-06-A | VERIFIED | resource tests |
| TDR-07-A | ORIGINAL_REQUIREMENT | Map supported T03, T09, T18 and new fixtures to exact node IDs/assertions/evidence. | TDR-02–03 | VERIFIED | fixture matrix |
| TDR-07-B | DERIVED_REQUIREMENT | Validate matrix node references resolve. | TDR-07-A | VERIFIED | matrix validation test |
| TDR-08-A | ORIGINAL_REQUIREMENT | Decide and document deterministic generated-case strategy versus Hypothesis without misrepresentation. | None | VERIFIED | review/ledger decision |
| TDR-09-A | ORIGINAL_REQUIREMENT | Preserve explicit unsupported/non-success outcomes for nested, cross-page, shaded, scanned cases. | None | VERIFIED | fixture and completeness tests |
| TDR-10-A | ORIGINAL_REQUIREMENT | Preserve existing equivalence benchmark and add deterministic scaling/counter matrix. | TDR-06 | VERIFIED | machine-readable evidence |
| TDR-10-B | ORIGINAL_REQUIREMENT | Measure peak-memory/allocation proxy, retention, comparisons, iterations, refusal, and output equivalence. | TDR-10-A | VERIFIED | scaling artifact |

The original design and historical P3/P4 records remain unchanged; this section is the current authorized execution record and does not reopen R0–R4 or authorize R5.

## 9. Follow-up implementation and qualification result — 2026-11-29

| TDR | Current disposition | Implementation/evidence |
|---|---|---|
| TDR-01 | VERIFIED | `table_topology.py` now groups observations by owner/configuration/geometry, fuses compatible agreement and hybrid evidence, retains contributing IDs/methods/source references, and refuses dimensional/identity/ownership conflicts. `test_real_pdf_production_path_fuses_distinct_detector_observations` proves the production segment → detect → resolve seam. |
| TDR-02 | VERIFIED | Accepted borderless alignment requires independent row and column evidence and projects a provider-compatible table into the existing pipeline. `test_real_pdf_borderless_wrapped_table_pipeline` uses a real PyMuPDF PDF with no drawings and proves canonical output, conservation, and completeness-facing topology. |
| TDR-03 | VERIFIED | Alignment discovery groups visual continuation lines into logical cells, records continuation origins, and uses logical row edges for assignment. The real-PDF test proves one body row, merged description content, correct quantity/price ownership, and no duplicate output. |
| TDR-04 | VERIFIED within bounded corpus | `table_contracts.py::validate_document_flow` validates an authoritative document atom universe against exactly one typed final disposition; completeness accepts the validation inputs and fails closed on omissions/duplicates. Real-PDF and adversarial mutation tests execute the contract and JSON persistence boundary. Broader corpus replay remains outside the executed selection. |
| TDR-05 | VERIFIED | `ConfidenceVector` exposes independent region/row/column/occupancy/span dimensions, provenance, and explicit unavailable reasons; it is serialized with topology and cannot override topology/content validation. |
| TDR-06 | VERIFIED with provider limitation documented | `inspect_table_regions(max_candidates=...)` refuses before application retention and records provider-internal materialization separately; capture/runner/segment propagate the bound. Provider APIs that return a materialized list cannot be claimed pre-provider bounded. |
| TDR-07 | VERIFIED for T03/T09/T18 and TDR follow-up | The fixture matrix now maps supported classes to exact nodes and assertion descriptions; the matrix-resolution test validates the critical references. |
| TDR-08 | VERIFIED decision | No Hypothesis dependency was added. Deterministic generated cases, reproducible real-PDF fixtures, explicit mutation vectors, counters, and serialized manifests are retained; this is not represented as randomized property testing. |
| TDR-09 | VERIFIED non-success scope | Nested, cross-page, shaded/no-stroke, and scanned-image-only cases remain explicit unsupported/unverified/no-phantom outcomes; no successful canonical promotion was added. |
| TDR-10 | VERIFIED bounded qualification | Existing reference/optimized equivalence is preserved. New `tdr_scaling_manifest.json` records deterministic wall time, `tracemalloc` peak allocation, assignments, and resource refusal across small/medium/large cases. Absolute timing gates were not added. |

The follow-up selection, source changes, evidence manifest, and documentation references are recorded in the working tree. This section does not claim R5, cross-platform, server, or project-wide qualification.


## 10. Independent adversarial review of TDR implementation commit aad1029 — 2026-11-30

**Reviewed commit:** `aad1029c9b3c5eab000866094412760d956b3a47`  
**Parent:** `0c96a403f6d5b0d78c62075a3f8fe775e1b74b76`  
**Branch:** `feat/pdf-extraction-integrity-reconstruction`  
**Review basis:** committed source, tests, manifests, fixture matrix, plans, and ledgers. This was a source/evidence review; tests were not executed independently during this review.

### Review disposition

**PARTIAL — the commit is valid and materially advances the design, but the report's overall COMPLETE disposition and several VERIFIED labels are not supported by the committed tests.**

The commit changes 20 files (1,288 additions, 74 deletions) and is present at the branch head. The following findings require remediation or narrower qualification.

| Finding | Severity | Affected TDR | Finding and evidence | Required closure |
|---|---|---|---|---|
| TDR-RV-01 | P1 | TDR-01 | `test_real_pdf_production_path_fuses_distinct_detector_observations` copies one accepted observation, changes its candidate ID and strategy label to `text-alignment`, and submits the copy beside the original. This proves that the production seam carries two differently labelled observations, not that independent detector implementations produce and contribute independently derived evidence. | Exercise actual independent detector paths against the same real PDF. Assert each detector's independently generated boundaries, methods, source references, and candidate identity before fusion; then assert agreement, hybrid, and conflict outcomes without cloning or relabelling an observation. |
| TDR-RV-02 | P1 | TDR-02 | `test_real_pdf_borderless_wrapped_table_pipeline` invokes `segment_page`, `detect_page`, `resolve_page`, and `emit_nodes` directly. It does not invoke `capture_page` or `verify_completeness`. The test therefore does not prove the required capture-to-completeness path. | Add a real-PDF test traversing capture, segmentation, detection, resolution, topology, canonical emission, document source accounting, and completeness. Assert no stroked/vector table evidence, independent row/column evidence, source ownership, canonical output, and final completeness disposition. |
| TDR-RV-03 | P1 | TDR-03 | The wrapped text in the same borderless fixture follows the first visual row `alpha / 10 / 25`; the expected output puts `alpha\nwrapped description line` in the table headers. The fixture demonstrates a wrapped header, not a multi-line data-row description whose quantity and price remain on that logical row. | Add a fixture with a preceding header and a distinct data row containing a wrapped description plus quantity and price. Assert the description continuation is owned by that data-row cell, quantity/price remain on the same row, logical row count is correct, and no phantom row or duplicate text is emitted. |
| TDR-RV-04 | P1 | TDR-04 | The new `verify_completeness` hook is optional: the production call in `structure.py` does not pass `source_atom_inventory` or `document_flow`. `inventory_from_document_extraction` is not wired into that production call. The new test validates the standalone helper, but its completeness assertion permits either `CERTIFIED` or `NOT_CERTIFIED` and only checks that no flow finding exists. The borderless test constructs arbitrary atom IDs from text strings and manually assigns every atom to a table; it does not derive and reconcile the actual extracted source universe against actual canonical table and ordinary-flow output. | Integrate authoritative inventory construction and final disposition derivation into the actual attach/completeness path. Prove accepted table atoms, ordinary-flow atoms, rejected candidates, unresolved atoms, unsupported atoms, and failures are partitioned exactly once. Add production-path omission/duplication mutations and assert certification fails on each. Prove archive/reload retains the same atom identities and dispositions. |
| TDR-RV-05 | P2 | TDR-05 | `ConfidenceVector.from_candidate` assigns row and column confidence of `1.0` whenever `candidate.rows > 0` or `candidate.columns > 0`. A positive count is not evidence of perfect boundary confidence. The vector is typed and serializable, but those two values are not independently measured confidence dimensions. | Either derive each dimension from its own evidence and a documented calibration/derivation contract, or represent it as unavailable until such evidence exists. Do not use `1.0` as a proxy for the existence of a count. Add tests distinguishing evidence availability from confidence magnitude. |
| TDR-RV-06 | P2 | TDR-07 | The T09 matrix description says the test proves a logical body-row continuation, but the test asserts the continuation is in the header. The T18 node only tests capture geometry/page identity; it does not assert table-topology degradation or absence of fabricated canonical table output. The matrix-resolution test checks that names exist and appear in the matrix, not that their assertions prove the stated behavior. | Correct T09 after TDR-RV-03 is fixed. Add a rotated-table assertion that exercises the table pipeline and proves either normalized topology/canonical ownership or the explicitly intended non-success result. Strengthen matrix validation so the referenced tests and their expected assertions are genuinely aligned with the fixture claims. |
| TDR-RV-07 | P2 | TDR-09 | The new unsupported-scope test constructs synthetic `Block` metadata and asks the emitter to reject it. This verifies an emission guard, but does not independently demonstrate that actual nested, cross-page, shaded/no-stroke, and scanned-image-only inputs are detected and classified into the stated non-success outcomes. | Keep the existing scope restriction. Add representative source fixtures or explicitly map existing source-level tests for each unsupported class, asserting the real detector/pipeline result and completeness disposition. Do not promote any class to successful reconstruction. |

### Evidence and qualification observations

1. The result manifest records the fast-tier 16 failures as the same approved residual set, but does not contain the current run's exact failure node IDs or raw output digest. Its pointer to the earlier `rv_fast_nonserver.txt` is not, by itself, a reproducible comparison of the new 1,800-node run against that prior run. Preserve the claim as reported, but qualify it as not independently reproducible from the committed TDR manifest until current failure IDs/output are retained and compared.
2. The scaling manifest is useful bounded evidence: it records one run per case and uses `tracemalloc` as a Python allocation proxy. The 250-row/2,000-box case is a resource refusal, not successful large-input reconstruction. Keep the qualification explicitly bounded; do not describe it as an RSS/native-allocation measurement or a broad asymptotic proof.
3. TDR-06 is appropriately qualified with the PyMuPDF provider-materialization limitation documented. The provider returns a materialized candidate list before the application can enforce its retention boundary.
4. TDR-08's decision not to add Hypothesis is acceptable as a documented dependency/test-strategy decision, provided deterministic generated cases are not described as randomized property testing.
5. The commit and branch-head state were verified. The commit is unsigned according to GitHub's verification metadata; no signing requirement was found in the reviewed project instructions. No independent test execution or local working-tree inspection was performed in this review.

### Corrected status

| TDR | Review status |
|---|---|
| TDR-01 | IN_PROGRESS — independent detector evidence not demonstrated |
| TDR-02 | IN_PROGRESS — capture/completeness integration missing |
| TDR-03 | IN_PROGRESS — data-row continuation acceptance not tested |
| TDR-04 | IN_PROGRESS — validator exists, but production inventory/flow integration is absent |
| TDR-05 | IN_PROGRESS — row/column confidence values are not valid measurements |
| TDR-06 | VERIFIED WITH PROVIDER LIMITATION — bounded application-controlled admission only |
| TDR-07 | IN_PROGRESS — T09/T18 traceability claims need correction |
| TDR-08 | VERIFIED DECISION — deterministic strategy retained; no Hypothesis dependency |
| TDR-09 | PARTIAL — emission guard is tested; source-level classification evidence is incomplete |
| TDR-10 | VERIFIED BOUNDED QUALIFICATION — one-run measurements and Python allocation proxy only |

The earlier P3/P4 and R1–R4 dispositions, accepted R0 interpretation, and R5 boundary remain unchanged. This review does not invalidate the useful implementation already committed; it corrects the completion claim to match the evidence. The authorized next action is a focused remediation of TDR-RV-01 through TDR-RV-07, followed by updated tests, manifests, fixture mappings, and ledger status. No new implementation scope is implied beyond the existing TDR authorization.

## 11. RV-01–RV-07 remediation disposition — 2026-11-30

The authorized remediation was implemented from review revision `fc633d9` without reopening R0–R4, P3/P4, or R5. The seven findings are **VERIFIED** within the bounded table scope:

| Finding | Status | Closure evidence |
|---|---|---|
| RV-01 | VERIFIED | `tables.py` admits independently produced provider-text and alignment observations only after independent alignment validation; `test_real_pdf_production_path_fuses_distinct_detector_observations` asserts distinct candidate IDs, strategies, boundaries, and production fusion; direct tests retain source references and conflict refusal. |
| RV-02 | VERIFIED | `test_real_pdf_borderless_wrapped_table_pipeline` executes capture, segment, detect, resolve, topology, emission, production-derived source flow, archive-backed completeness, and certification on a no-drawing PDF. |
| RV-03 | VERIFIED | The same test has a distinct header, wrapped body description, quantity/price on that logical row, a subsequent body row, continuation origin `[1,0]`, two logical rows, canonical conservation, and archive round-trip. |
| RV-04 | VERIFIED | `structure.py` now derives inventory and final flow from captured extraction and emitted nodes; attach-path coverage asserts the production call supplies both; real-PDF mutation tests reject omission, duplication, foreign atoms, and archive-reloaded identity drift. |
| RV-05 | VERIFIED | `ConfidenceVector.from_candidate()` derives row/column values from boundary evidence and reports count-only dimensions unavailable; serialized tests distinguish evidence availability from confidence magnitude. |
| RV-06 | VERIFIED | T09/T18 matrix mappings now describe actual body-row and rotated-pipeline assertions; the matrix test validates semantic claim phrases in addition to exact node resolution. |
| RV-07 | VERIFIED | `test_source_level_unsupported_fixtures_are_not_successful_tables` drives real nested, cross-page, shaded/no-stroke, and scanned-image-only PDFs through capture/discovery/segmentation/detection/resolution/emission and asserts no fabricated canonical table; source diagnostics remain explicit where available. |

The focused qualification selection passed 11 tests; the table/document selection passed 108 tests; the document/completeness selection passed 213 tests with one expected skip. The current fast non-server run collected 1,801 nodes, executed 1,722, passed 1,694, failed 16, skipped 12, and deselected 79; its exact failure-node set is equal at the node-list level to the approved 16-node baseline in `verification/fixtures/phase4/rv_20261129/rv_fast_nonserver.txt`. The raw current output is retained at `verification/fixtures/phase4/tdr_20261129/tdr_fast_nonserver_current.txt`. TDR-06, TDR-08, TDR-10, unsupported scope, and R5 limitations remain as previously bounded.

## 12. Follow-up adversarial review: row classification and source ownership — 2026-11-30

**Reviewed revision:** `f33d92e52329bb6709c97a59123b035c2123d98d`. Source inspection only; no new tests were executed by the reviewer.

### Disposition

The reproduced first-row merge and final-row duplication correction is verified for the specific regression fixtures and reported test scope. The fix addresses the observed row-coordinate mismatch. It does not establish general safety of structural-row classification, source-line ownership, or the semantic validity of the `pre_row` mapping behavior. Fixture names are test identifiers only; they are not product concepts or special cases. The following findings extend, but do not invalidate, the fixture-specific correction or RV-01–RV-07 closure.

### RV-08 — P1: residual cell-occupancy row-deletion heuristic

**Location:** `src/learning_platform/pipeline/document/segment.py`, post-`_split_cell_columns()` matrixed-group cleanup.

Production code still removes the first matrix row when it has exactly one populated cell and the second row has at least two. Cell occupancy is not reliable structural evidence: a legitimate sparse data row, section/grouping row, or other source row can satisfy the same condition. The platform must not presume that a table has a title or header, or that its first row has any particular semantic role.

**Required implementation and acceptance criteria:**
1. Remove cell-occupancy-only classification as sufficient evidence for deleting a row. Position, populated-cell count, or density of adjacent rows cannot independently establish that a source row is structural, non-content, a title, or a header.
2. Permit removal only with explicit, independently established structural evidence. If ambiguous, preserve the row as content or emit a typed unresolved diagnostic; never silently discard it.
3. Make structural-row removal an atomic validated transformation across `cells`, `grid_rows`, `row_bands`, spans, cell bars, line row IDs, and bbox. If vectors cannot be reconciled, retain/refuse the transformed representation.
4. Add generic fixtures for a sparse first row followed by a denser row, a one-cell section/grouping row with independently established structural evidence, an ordinary one-cell data row, and tables with no header/title semantics. Assert that source rows are preserved unless a separately evidenced transformation applies.
5. Preserve all existing regression fixtures (including the fixtures currently named DD/FF and EE), graph behavior, and multi-table independence. Treat fixture names as test identifiers only. Do not assert two-tier-header support unless a source-backed fixture demonstrates that structure and the intended mapping.

### RV-09 — P1: geometric containment is not source-line ownership

**Location:** `src/learning_platform/pipeline/document/table_builder.py`, `_rebuild_inferred_grid()` prose-line recovery.

The original-group vertical-extent check is a material improvement, but geometry alone does not prove ownership. Without a home frame, captions, annotations, overlapping columns, or neighboring unframed tables may fall inside the group bounds.

**Required implementation and acceptance criteria:**
1. Treat original source-block/source-line identity and ownership as primary evidence; geometry is a compatibility constraint, not proof of ownership.
2. Require compatible table-region and row-band membership before admission.
3. Refuse admission if a line is already owned by another table/group or ownership is ambiguous.
4. Deduplicate by stable source identity, not text; distinct repeated text at distinct locations must remain distinct.
5. Add unframed side-by-side-table fixtures with overlapping vertical ranges and caption/annotation fixtures geometrically inside a table bbox.
6. Assert each recovered line is admitted once, foreign lines are not pulled into the table, and rejected lines remain in ordinary flow or receive an explicit unresolved disposition.

### RV-10 — P1: retained-line uniqueness is not a source-to-canonical partition

**Location:** `tests/unit/test_a2_p16_table_row_integrity.py` and canonical emission/archive boundary.

The existing uniqueness assertion covers retained matrixed lines only. It cannot prove that every original source line has exactly one final owner; a line lost before the retained collection is built, or content emitted from orphaned cached cells, can evade it.

**Required implementation and acceptance criteria:**
1. Capture an authoritative source-line inventory before segment cleanup and inferred-grid recovery.
2. Trace each source identity through segment, matrixed group, topology, canonical cell emission, archive serialization/reload, and completeness/certification.
3. Require exactly one terminal disposition per source: canonical cell, ordinary document flow, explicit unresolved/unsupported outcome, or typed extraction failure.
4. Reject zero-owner and multiple-owner mutations, foreign-line admission, orphan cached-cell content without source provenance, and archive identity drift.
5. Verify the same ownership/disposition mapping after archive reload and completeness evaluation.

### Cross-cutting invariants

- Row IDs, line row IDs, row bands, cell rows, spans, and evidence must be mutually reconcilable.
- Structural-row removal requires explicit evidence and atomic metadata reconciliation.
- Geometry constrains ownership but does not establish ownership.
- Cached matrix cell text cannot independently create canonical source content without source-line provenance.
- Every source atom has exactly one terminal canonical/flow/unresolved/failure disposition.
- Ambiguity remains explicit and non-successful.
- Do not presume `pre_row` represents a valid two-tier-header feature. Inspect and document its actual mapping contract; retain, change, or remove it only based on source-backed evidence and row-identity invariants. A synthetic mapping test alone does not establish a supported source-table structure.

### Follow-up inventory

| ID | Priority | Required outcome | Status |
|---|---|---|---|
| RV-08 | P1 | Remove occupancy-only row deletion; require explicit source-backed structural evidence and atomic row-state transformation | OPEN |
| RV-09 | P1 | Strengthen source-line admission beyond geometric containment | OPEN |
| RV-10 | P1 | Prove exactly-once source-to-canonical disposition through archive reload and completeness | OPEN |

The next Luna execution should be bounded to RV-08–RV-10 and use these acceptance criteria. Preserve RV-01–RV-07 and the verified fixture-specific row-integrity correction without adding fixture-specific production behavior. This review does not authorize unrelated refactoring, new dependencies, nested/cross-page support, or R5 qualification.
