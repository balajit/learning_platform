# ChatGPT Project Ledger

**Repository:** `balajit/learning_platform`  
**Branch context:** `feat/pdf-extraction-integrity-reconstruction`  
**Purpose:** Durable record of owner decisions, interpretations, and review conclusions made during ChatGPT-assisted project work. This ledger supplements—not replaces—the implementation plan and engineering recommendations ledger.

---

## 2026-11-29 — Owner authorization: accept R0 failure-count comparison as improvement

**Decision owner:** Project owner  
**Related evidence commit:** `88730cc` — `docs(pdf): complete authorized R0 evidence`  
**Related evidence:** `verification/fixtures/phase4/r0_20261129/r0_result_manifest.json`, `all_nonserver_failure_nodes.txt`, `all_nonserver_run.txt`

### Owner decision

The owner explicitly authorizes treating the R0 comparison of the approved baseline failure counts (39-node approved `origin/main` baseline and the preserved historical 38-node baseline) against the recovered current all-non-server result of 21 failures as an improvement.

This is the accepted project-level baseline interpretation for R0. Do not continue to characterize the 39/38-versus-21 result as an unapproved comparison or withhold the improvement conclusion on the basis that the baseline run selected the fast-tier population while the current run selected the all-non-server population.

### Recorded result

| Reference | Failure count | Current result | Reduction |
|---|---:|---:|---:|
| Owner-authorized `origin/main` baseline | 39 | 21 | 18 fewer failures (46.2%) |
| Preserved historical baseline | 38 | 21 | 17 fewer failures (44.7%) |

The current all-non-server run completed with 21 failures, 1,715 passes, 15 skips, 12 deselections, and 14 warnings. Its 21 failure node IDs are contained in the owner-authorized 39-node baseline failure set. The raw output and SHA-256 evidence are retained in the R0 evidence directory and referenced by the result manifest.

### Interpretation and reporting rule

- Report the result as an **owner-authorized improvement from 39/38 baseline failures to 21 current failures**.
- Preserve both baseline records: the 39-node owner-authorized baseline and the historical 38-node baseline. Do not silently replace one with the other.
- The observed reduction is 18 failures relative to 39 and 17 relative to 38.
- This owner decision authorizes the project-level failure-count comparison despite the different selected test populations. It does not change the recorded collection populations, manufacture a same-population baseline run, or claim serial/xdist equivalence.
- Retain the exact node-ID containment evidence and the population metadata so later reviewers can see precisely what was compared.
- Do not reopen this accepted R0 interpretation as a blocking issue in R1–R4 planning. Any later qualification that requires same-population serial/xdist comparison remains governed by the existing R5 requirements.

### Scope and authorization

This decision concerns interpretation of the R0 baseline comparison only. It does not authorize R1–R4 implementation, change the OCR deferral, or alter the existing package sequencing and acceptance criteria.


---

## 2026-11-29 — Review disposition: R1-R4 closure requires bounded remediation

**Review target:** ec07eed024fe4a5c10dc3a68da85d32fee5d994a (branch feat/pdf-extraction-integrity-reconstruction)  
**Reviewed commits:** 6492c48, 388c0f1, 9959db6, a822bd3, ec07eed  
**Remediation plan:** docs/plans/pdf-extraction-integrity-r1-r4-review-remediation-plan-20261129.md

### Review disposition

The implementation contains substantive R1-R4 improvements, but the review does not accept the claim that all four packages are fully closed at ec07eed. The disposition is bounded remediation, not a rejection of the overall architecture or a request to rewrite completed work.

### Findings recorded

| ID | Severity | Package | Finding |
|---|---|---|---|
| RV-01 | P1 | R2 | verify_completeness() does not reconcile document-level DocumentExtraction.coverage and top-level failures. Failed document facets can therefore be omitted from certification derivation. |
| RV-02 | P1 | R2 | capture_document() numbers explicit page subsets by subset-local enumeration, losing original source page identity for later partitions. |
| RV-03 | P1 | R4 | Full geometric rectangle-union coverage is still used as sufficient for native_only; geometry is not proof of semantic content completeness. |
| RV-04 | P2 | R1 | Worker output persistence and archive round-trip are tested separately; a single production-seam worker-to-archive-reload test is missing. |
| RV-05 | P2 | R3 | Invocation-budget evidence does not demonstrate per-strategy counts across every supported public path identified by the plan. |
| RV-06 | P2 | Documentation | The implementation plan contains stale R3/R4 PARTIAL/IN PROGRESS headings alongside VERIFIED criteria and closure inventory. |

### Required interpretation

- RV-01 through RV-03 are implementation correctness defects and block acceptance of the corresponding package gates.
- RV-04 and RV-05 are qualification gaps; they require executable tests and reproducible evidence, not merely narrative assertions.
- RV-06 requires the authoritative status to be made internally consistent while preserving historical execution notes.
- The existing R1-R4 implementation is retained unless a finding requires a narrowly scoped correction.
- The owner-authorized R0 comparison of 39/38 baseline failures versus 21 current failures remains accepted as an improvement and is not reopened by this review.
- R5 remains a separate qualification phase. This review does not authorize expanding the remediation into R5 serial/xdist, cross-platform lockfile, or full-suite qualification.
- The remediation plan is the execution source of truth for these six review items. Update the existing engineering recommendations ledger and this decision ledger as evidence/status changes; do not create duplicate tracking documents.

### Authorization boundary

The owner requested a remediation plan and Luna execution prompt for the six identified findings. Work is limited to the atomic acceptance criteria in the remediation plan. No unrelated detector redesign, pipeline rewrite, schema migration, compatibility branch, or R5 expansion is authorized. Existing AGENTS.md commit-approval discipline remains in force: implementation and test changes remain uncommitted until the owner explicitly approves the specific commit.

---

## 2026-11-29 — Review remediation execution result

**Execution revision:** `b04ef50b1aa191c0322da6bf7fbc3e9d5e27039d` before remediation edits

### Recorded result

RV-01 through RV-05 are verified within the bounded remediation scope. RV-01 and RV-02 correct document-level completeness accounting and preserve original source page identity across explicit page parts. RV-03 makes geometric native coverage diagnostic rather than semantic proof. RV-04 proves the actual worker payload traverses binding, archive serialization/reload, and completeness. RV-05 qualifies discovery ownership and invocation budgets across supported public paths. RV-06 is verified by reconciling the original plan headings, historical notes, recommendations ledger, and this ledger.

The focused remediation selection passed 40 tests with one skip; the relevant package regression passed 282 tests with one skip. The fast non-server tier collected 1,790 tests and executed 1,711 tests with 1,683 passes, 16 approved residual failures, 12 skips, and 79 deselections; no new failure node was observed. Raw outputs and hashes are recorded in `verification/fixtures/phase4/rv_20261129/rv_result_manifest.json`.

R5 remains separate and the owner-authorized R0 39/38-to-21 improvement remains accepted without reinterpretation. No commit or push was performed by this remediation execution.
---

## 2026-11-29 — Original table-structure design gap review

**Reviewed branch:** `feat/pdf-extraction-integrity-reconstruction`  
**Reviewed revision:** `a9d2d2a1414cd9572b08f5db358d9bfed1f24e12`  
**Design source:** User-supplied *Implementation design: table structure reconstruction in `learning_platform`*  
**Review artifact:** `docs/chatgpt/designs/table-structure-reconstruction-gap-review-20261129.md`

### Disposition

The original table design is substantially implemented for the owner-approved qualified scope. The existing detector boundaries, shared topology/evidence contracts, source/ownership validation, fail-closed canonical emission, bounded inference, resource safeguards, and P4 fixture/benchmark evidence are retained. The earlier `docs/reviews/table-design-ledger-reconciliation-20261129.md` `READY` result remains scoped and is not a claim that every original-design capability is complete.

### Remaining gaps recorded

- **TDR-01:** production cross-detector evidence fusion is not established; the shared reconciler treats multiple candidates as unresolved and the production attachment path supplies singleton candidates.
- **TDR-02:** synthetic borderless slot inference exists, but pure borderless acceptance through the production pipeline and canonical output is not demonstrated.
- **TDR-03:** the mapped wrapped-description test checks slot assignment, not one logical row with continuation text in the same cell.
- **TDR-04:** document-wide exactly-once source-atom flow accounting remains explicitly deferred; table-local contract validation is not a document-wide source partition proof.
- **TDR-05:** the proposed independent region/row/column/occupancy/span confidence dimensions are not represented as one typed confidence contract.
- **TDR-06:** `max_table_candidates` is enforced after discovery at topology attachment, not as a pre-discovery admission bound.
- **TDR-07/TDR-10:** T03/T18 test traceability and broad scaling/peak-memory evidence need stronger qualification.
- **TDR-08/TDR-09:** Hypothesis adoption is deferred; nested/cross-page and shaded/scanned table promotion remain explicit unsupported/non-success scope.

### Required interpretation

- Preserve completed P3/P4 and R1–R4 results within their documented scopes.
- Do not change the accepted R0 baseline interpretation.
- Do not count proposal/unverified/unsupported table outcomes as successful canonical reconstruction.
- Treat TDR-01–TDR-10 as review findings and recommendations, not implementation authorization.
- No source changes, new dependencies, detector-threshold changes, schema migrations, Docling work, nested/multi-page support, or broader qualification are authorized by this review.

### Next action

Obtain owner direction on whether to authorize the narrow follow-up for TDR-01–TDR-03 and whether TDR-05/TDR-06 are required product contracts. Keep TDR-04 and explicitly unsupported classes separately gated.

---

## 2026-11-29 — Owner authorization: complete original table design gaps

The owner authorizes implementation and qualification of TDR-01 through TDR-07 and TDR-10, explicit engineering-decision/test-strategy completion for TDR-08, and truthful non-success verification for TDR-09. TDR-04 is no longer deferred. The authorized scope includes source, tests, deterministic real-PyMuPDF fixtures, pipeline/archive/completeness integration, resource controls, performance/memory evidence, and updates to existing plans, fixture matrices, reviews, and ledgers.

The authorization preserves completed P3/P4 and R1–R4 behavior, the accepted R0 interpretation, the existing topology/canonical contracts, and the no-duplicate-module architecture. It excludes Docling, nested/cross-page/shaded/scanned successful promotion, R5 qualification, schema migration, unrelated rewrites, and commit/push until separate owner approval.

The live atomic inventory is recorded in section 8 of `docs/chatgpt/designs/table-structure-reconstruction-gap-review-20261129.md`. The implementation starts from revision `0c96a40` on `feat/pdf-extraction-integrity-reconstruction` with one pre-existing task ledger modification recorded before source work.

---

## 2026-11-29 — Original table-design follow-up execution result

TDR-01 through TDR-10 are implemented and qualified within the bounded scope recorded in the gap-review section 9. The shared topology boundary now fuses same-region detector observations deterministically, accepts independent-evidence borderless tables through the real PyMuPDF production path, preserves wrapped logical-row continuation, validates a document-scoped exactly-once source-atom universe, serializes independent confidence dimensions, and records the actual candidate-admission/provider boundary.

The focused TDR selection is `tests/unit/test_table_reconstruction_tdr.py` and currently passes 10 tests with 6 warnings. The real-PDF tests prove no stroked borders, production fusion, rotated geometry identity, canonical wrapped-row output, unsupported-scope non-success, and fixture-matrix node resolution. TDR-10 evidence is in `verification/fixtures/phase4/tdr_20261129/tdr_scaling_manifest.json`; the large case is a measured deterministic resource refusal, not an overstated performance pass.

No Hypothesis dependency was added. Nested, cross-page, shaded/no-stroke, and scanned-image-only cases remain explicit non-success outcomes. P3/P4 and R1–R4 historical qualification, the accepted R0 interpretation, and R5 boundaries remain unchanged.


## 2026-11-30 — Independent review of TDR implementation commit aad1029

Reviewed committed source, tests, manifests, fixture matrix, and documentation for `aad1029c9b3c5eab000866094412760d956b3a47`. The commit is present at the branch head and contains 20 changed files. The review was source/evidence inspection; no tests were independently executed.

**Disposition: PARTIAL, not COMPLETE.** The implementation is substantial, but seven review findings require focused remediation or corrected qualification:

- **TDR-RV-01 / P1:** the real-PDF fusion test clones one accepted observation and relabels it as a second strategy; independent detector evidence generation is not demonstrated.
- **TDR-RV-02 / P1:** the borderless integration test skips `capture_page` and `verify_completeness`; the required full capture-to-completeness path is not proven.
- **TDR-RV-03 / P1:** the wrapped description is appended to the header row, not a data row with quantity/price retained on the same logical row.
- **TDR-RV-04 / P1:** document-flow validation is optional at `verify_completeness`; the production `structure.py` caller supplies neither inventory nor flow. The tests exercise a standalone validator and manually fabricated assignments, not automatic document-wide source accounting.
- **TDR-RV-05 / P2:** row/column confidence is set to 1.0 from positive row/column counts alone; count existence is not confidence.
- **TDR-RV-06 / P2:** T09 and T18 fixture descriptions overstate their test assertions; T18 checks extraction geometry, not table-topology degradation/canonical refusal.
- **TDR-RV-07 / P2:** unsupported-scope tests exercise synthetic emitter metadata, not source-level classification for each claimed input class.

**Scoped accepted work:** TDR-06 remains verified only at the first application-controlled boundary, with provider-internal PyMuPDF materialization explicitly outside the bound. TDR-08's deterministic testing decision is accepted. TDR-10 is accepted as bounded one-run `perf_counter`/`tracemalloc` evidence, not a broad scaling or native-memory proof. TDR-09 remains partial pending source-level outcome evidence.

The fast-tier 16-failure claim is retained as Luna's reported classification, but the committed TDR manifest does not include the current exact failure node IDs or raw output digest needed to reproduce the comparison.

Detailed finding descriptions, source/test references, corrected TDR statuses, and closure criteria are recorded in `docs/chatgpt/designs/table-structure-reconstruction-gap-review-20261129.md` §10.

The owner authorized committing this review/ledger update. This documentation commit does not modify source code, tests, implementation behavior, or the existing TDR implementation commit. The next implementation action is limited to TDR-RV-01 through TDR-RV-07; R0–R4, historical P3/P4 evidence, and R5 boundaries remain unchanged.

## 2026-11-30 — RV-01–RV-07 remediation result

The authorized remediation is **VERIFIED** for all seven findings. Independent provider-text/alignment evidence now traverses the production fusion seam; the borderless fixture traverses capture through archive-backed completeness; wrapped descriptions are body-row cells with quantity/price ownership; production attach passes captured inventory and emitted flow into completeness; row/column confidence derives from boundary evidence or is unavailable; T09/T18 matrix claims are semantic and validated; and real nested, cross-page, shaded/no-stroke, and scanned-image-only sources remain explicit non-success outcomes. The focused, table/document, and document/completeness selections passed 11, 108, and 213 tests respectively (one expected document skip). The fast non-server run remains a bounded qualification with the same approved 16-node residual failure set; current raw output and the exact remediation manifest are retained under `verification/fixtures/phase4/tdr_20261129/`.

The original TDR-01–TDR-10 historical result remains preserved above; this entry closes only the seven authorized review findings and does not expand R5 or unsupported scope.


## 2026-11-30 — Follow-up adversarial review of matrixed table row ownership

**Reviewed revision:** `f33d92e52329bb6709c97a59123b035c2123d98d`  
**Review artifact:** `docs/chatgpt/designs/table-structure-reconstruction-gap-review-20261129.md` §12

### Disposition

The reproduced first-row merge and final-row duplication correction is verified for the named regression fixtures and reported test scope. The committed correction fixes the observed row-coordinate mismatch. The fixture identifiers are test-only labels, not platform concepts. The semantic purpose and source-backed correctness of the `pre_row` mapping remain unestablished.

A subsequent source review identified three broader P1 requirements not covered by the initial row-integrity regression fixtures:

- **RV-08 — Residual occupancy heuristic:** `segment.py` still removes a first row when it has one populated cell and the next row has at least two. This can delete legitimate sparse rows, section/grouping rows, or ordinary one-cell rows. Require explicit source-backed structural evidence; preserve ambiguous rows; update all row-aligned metadata atomically.
- **RV-09 — Geometric admission is not ownership:** the original-group extent constraint in `table_builder.py` is necessary but insufficient. Require source/block identity, region and row-band compatibility, no competing owner, and exactly-once admission.
- **RV-10 — Local uniqueness is not source partition:** inventory source lines before cleanup and prove exactly one canonical/flow/unresolved/failure disposition through archive reload and completeness. Reject dropped, duplicate, foreign, orphan-cache, and archive-identity mutations.

### Required interpretation

- RV-08–RV-10 are IMPLEMENTED within the bounded source-row and document-flow qualification below. The owner’s no-legacy development decision is intentional: geometry-only inferred-grid recovery is not retained as a compatibility contract.
- Preserve the fixture-specific row-integrity correction and RV-01–RV-07 results without adding fixture-specific production behavior.
- Do not presume title/header rows exist or infer their roles from position or occupancy.
- Establish `pre_row` semantics from source-backed fixtures and row-identity invariants; do not claim two-tier-header support from a synthetic mapping test, and do not remove the mapping without understanding its contract.
- Do not treat geometric containment as source ownership.
- Do not permit cached matrix cells to create canonical content without source-line provenance.
- Keep ambiguous or unsupported content explicit and non-successful.
- Validation results remain historical pre-commit evidence; the commit itself is not a test rerun.

### RV-08–RV-10 implementation result

The occupancy-only row deletion path is removed. Captured and provider-only lines carry deterministic source identities before segmentation; inferred-grid recovery requires distinct source identities and observed row-band evidence, while ambiguous single-line external content remains ordinary flow. Production document flow now preserves duplicate and foreign owners for `validate_document_flow()` instead of collapsing them with `setdefault()`. Archive reload retains the authoritative inventory and exactly-once ordinary-flow dispositions. `pre_row` is gated by explicit matrixed formation evidence; no source-backed two-tier-header capability is claimed.

Implementation notes, the source ownership contract, `pre_row` findings, and validation status are recorded under `docs/chatgpt/reviews/` and `docs/chatgpt/validation/`. The full applicable non-server qualification remains a required final execution gate.
- This review does not authorize unrelated refactoring, new dependencies, nested/cross-page support, or R5 qualification.

### Next action

Luna's next bounded implementation should use the atomic acceptance criteria in the design review §12 and `table-extraction-remediation.md`. The implementation prompt should refer to these repository documents rather than duplicate their requirements.


---

## 2026-11-29 — Post-implementation PDF extraction integrity review

**Reviewed branch:** \`feat/pdf-extraction-integrity-reconstruction\`  
**Reviewed HEAD:** \`b27e78c4f8a4933601b88e9bf4de6e48d0265acd\`  
**Review artifact:** \`docs/chatgpt/reviews/pdf-extraction-integrity-post-implementation-review-20261129.md\`  
**Disposition:** **REJECT independent integrity/certification closure; preserve the implementation as a remediation checkpoint.**

The review was source/evidence inspection only; no tests were independently executed. Historical R1–R4 and TDR package results remain scoped historical evidence and are not rewritten by this review.

### Findings recorded

- **PIR-01 / P1 — Census reconciliation:** native, archived, normalized, and semantic inventories are reported but not reconciled by identity/mapping or discrepancy rules before certification.
- **PIR-02 / P1 — Source ownership:** production flow assigns source atoms with no emitted owner to synthetic ordinary flow, which can mask dropped source content.
- **PIR-03 / P1 — Table failure propagation:** failed cell extraction can coexist with observed table coverage; failed accounting rows are not promoted to the completeness failure set.
- **PIR-04 / P1 — Image occurrence failure propagation:** per-occurrence resource/placement failures can be counted as represented; empty placement results do not necessarily fail aggregate coverage.
- **PIR-05 / P1 — OCR image identity:** OCR region identity selects the first page image xref rather than matching the figure to a captured image occurrence.
- **PIR-06 / P1 — OCR source lineage:** OCR-derived canonical spans lack stable archived OCR source references; OCR outcomes/transforms are not fully indexed for canonical provenance resolution.
- **PIR-07 / P1 — Glyph fidelity:** unresolved/lossy glyph mapping can retain valid source references and transformation IDs without blocking certification.
- **PIR-08 / P1 — Empty OCR result:** an unverified empty OCR result is counted as empty rather than unresolved and is labeled \`ocr_only\` despite containing no OCR text.
- **PIR-09 / P1 — Resource admission:** text/image/drawing/table limits are checked after expensive provider collections and payload materialization; OCR lacks a render-pixel/byte budget.
- **PIR-10 / P1 — Archive lifecycle:** \`attach_book()\` returns before archive binding when no valid canonical nodes/units are built.
- **PIR-11 / P2 — Reproducibility:** archive manifest omits effective extraction limits and material algorithm/provider configuration.
- **PIR-12 / P2 — Scope:** mixed native/OCR subregion reconstruction and broader malformed/encrypted/tagged/form/signature PDF classes remain unqualified or explicit non-success scope.
- **PIR-13 / P2 — Current-head qualification:** latest reviewed HEAD has no independent test rerun in this review and GitHub returned no combined-status records.

### Required interpretation

1. The critical issue is not absence of diagnostics; it is that some item-level failures and missing representations do not participate in the certification predicate.
2. Do not treat a successful census invocation as proof that the census agrees with archived/canonical evidence.
3. Do not treat a source atom's absence from emitted references as proof that it was represented by ordinary flow.
4. Preserve fail-closed table/OCR ambiguity and existing unsupported-scope decisions; do not broaden acceptance by weakening assertions.
5. Keep the reviewed SHA and historical test results distinct. No current-HEAD test result is claimed.
6. No production source changes, test changes, migrations, dependency additions, or commit/push of implementation remediation are authorized by this review.

### Remediation artifacts

- Architecture/design contract: \`docs/chatgpt/designs/pdf-extraction-integrity-certification-remediation-design-20261129.md\`
- Coding-agent implementation prompt: \`docs/chatgpt/reviews/pdf-extraction-integrity-certification-remediation-prompt-20261129.md\`
- Detailed findings and source references: \`docs/chatgpt/reviews/pdf-extraction-integrity-post-implementation-review-20261129.md\`

### Recommended order

Gate A: PIR-01–PIR-04, PIR-07, PIR-08 (certification soundness).  
Gate B: PIR-05–PIR-06 (OCR provenance).  
Gate C: PIR-09–PIR-10 (resource safety and archive lifecycle).  
Gate D: PIR-11–PIR-12 (reproducibility and supported-PDF scope).  
Gate E: PIR-13 (current-head qualification).

**Next action:** owner review and authorization of the bounded remediation prompt. This review itself is not implementation authorization.

---

## 2026-11-30 — Gate A certification-soundness execution result

**Branch:** `feat/pdf-extraction-integrity-post-implementation`
**Gate report:** `docs/chatgpt/validation/gate-a-pdf-extraction-integrity-validation-20261130.md`
**Manifest:** `verification/fixtures/phase4/pir0_20261129/gate_a_result_manifest.json`
**Disposition:** **VERIFIED and owner-approved for the authorized Gate A scope; Gate B remains separately unauthorized.**

PIR-01 census reconciliation, PIR-02 source-flow mapping/deletion proof, PIR-03 table-cell failure propagation, PIR-04 image failure propagation, PIR-07 unresolved mapping blocking, and PIR-08 empty-OCR semantics were implemented and verified for the exercised production/archive scope. Focused qualification passed 239 tests with 1 skipped; the complete PostgreSQL-backed population passed 1,806 tests with 9 skipped and 14 warnings. Gates B–E were not started.

---

## 2026-11-30 — Gate B OCR provenance execution result

**Gate report:** `docs/chatgpt/validation/gate-b-pdf-extraction-integrity-validation-20261130.md`
**Manifest:** `verification/fixtures/phase4/pir0_20261129/gate_b_result_manifest.json`
**Disposition:** **VERIFIED and owner-approved for the authorized Gate B exit condition; Gate C authorized separately.**

PIR-05 now resolves OCR to exact captured image occurrences/resources/digests, and PIR-06 indexes OCR region/span/transformation lineage through archive reload and certification mutations. Focused qualification passed 220 tests with 1 skipped; the complete PostgreSQL-backed population passed 1,808 tests with 9 skipped and 14 warnings. Gates C–E were not started.

## 2026-11-30 — Gate B evidence-plan completion

The remaining Gate B evidence obligations are now executed: repeated-resource/multiple-occurrence identity, ambiguous-match refusal, wrong resource/digest mutations, required provenance metadata loss, provider/version/confidence/policy/render metadata archive persistence, and final full qualification. The focused population passed 222 tests with 1 skipped; the complete PostgreSQL-backed population passed 1,810 tests with 9 skipped and 14 warnings. Gate B remains verified pending owner review; Gates C–E were not started.

Final full-run evidence: `verification/fixtures/phase4/pir0_20261129/gate_b_full_current.txt`, SHA-256 `d74f62daedf78daafad5e65c803db39b3c92b682048b8d296d01166fa7556d0f`.

## 2026-11-30 — Gate B approval and Gate C authorization

Owner approved Gate B and authorized Gate C for PIR-09 and PIR-10. Gate C scope is pre-materialization resource safety and durable zero-node archive/lifecycle outcomes; Gates D–E remain unauthorized.

## 2026-11-30 — Gate C resource/lifecycle execution result

**Gate report:** `docs/chatgpt/validation/gate-c-pdf-extraction-integrity-validation-20261130.md`
**Manifest:** `verification/fixtures/phase4/pir0_20261129/gate_c_result_manifest.json`
**Disposition:** **VERIFIED and owner-approved for the authorized Gate C exit condition; Gate D authorized separately.**

PIR-09 resource admission and PIR-10 zero-node archive lifecycle are implemented and qualified. Focused qualification passed 253 tests with 1 skipped; the complete PostgreSQL-backed population passed 1,813 tests with 9 skipped and 14 warnings. Gates D–E were not started.

## 2026-11-30 — Gate C approval and Gate D authorization

Owner approved Gate C and authorized Gate D for PIR-11 and PIR-12. Gate D scope is effective configuration/reproducibility identity and supported-PDF classification; Gate E remains unauthorized.

## 2026-11-30 — Gate D reproducibility/supported-scope execution result

**Gate report:** `docs/chatgpt/validation/gate-d-pdf-extraction-integrity-validation-20261130.md`
**Manifest:** `verification/fixtures/phase4/pir0_20261129/gate_d_result_manifest.json`
**Disposition:** **VERIFIED and owner-approved for the authorized Gate D exit condition; Gate E authorized separately.**

PIR-11 effective configuration identity and PIR-12 bounded supported-PDF classification are implemented and qualified. Focused qualification passed 255 tests with 1 skipped; the complete PostgreSQL-backed population passed 1,815 tests with 9 skipped and 14 warnings. Gate E was not started.

## 2026-11-30 — Gate D approval and Gate E authorization

Owner approved Gate D and authorized Gate E for PIR-13 current-head qualification, baseline comparison, runner equivalence, and status-record evidence.

## 2026-11-30 — Gate F post-gate adversarial remediation result

**Gate report:** `docs/chatgpt/validation/gate-f-pdf-extraction-integrity-validation-20261130.md`
**Manifest:** `verification/fixtures/phase4/gate_f_20261130/gate_f_result_manifest.json`
**Disposition:** **VERIFIED FOR EXERCISED SCOPE WITH OWNER-APPROVED F4 PLATFORM EXCEPTION.**

Native PDF processing remains independent of OCR; OCR is deferred until native PDF processing is complete and remains a downstream stage. The verified focused report records 283 passed with 1 skipped; the complete serial population passed 1,823 tests with 9 skipped and 14 warnings. Most individual F-gate checks were executed serially. xdist was used only for final aggregate verification at the owner's request and is supplementary evidence. The final xdist aggregate also records 1,823 passed, 9 skipped, and 0 failed (21 warnings). Matching aggregate counts do not establish per-test equivalence. The prior 294 focused-test count in this ledger was stale and is corrected to the verified report count of 283. F4 provider materialization is accepted as an owner-approved PyMuPDF platform limitation.

## 2026-11-30 — Owner-approved F4 platform limitation

Owner approved accepting PyMuPDF provider-internal materialization as the bounded F4 platform limitation. Spatial partitioning and non-destructive derived-table semantics are required and implemented; no content-loss shortcut is authorized.

## 2026-11-30 — M0 scientific equation handling inventory

M0 completed source-backed inventory and phased planning on `feat/math-equation-handling` at `ba91ef40f483a61f281749b73921ba1e19091e6d`. The existing generic math reconstruction foundation is preserved; EQ-001–EQ-007 remain planned domain-contract/coverage work. No production code or tests were changed/run. M1 requires separate owner authorization.

## 2026-11-30 — M1 initial domain-neutral contract slice

Owner-authorized M1 work initially exposed the existing math symbol registry to shared admission consumers, added versioned expression/rendering/domain metadata to reconstruction evidence, and added deterministic contract tests. At that initial slice, M1 remained in progress; no chemistry, solved-problem, OCR integration, or M2–M5 implementation was started.

M1 continuation added registered multi-codepoint token boundaries, explicit rendering-status precedence, and layout serialization/reload coverage. The remaining compatibility and unknown-symbol work was completed in the closure qualification below.

## 2026-11-30 — M1 closure qualification

M1 authorized work is complete. The authoritative registry now covers marker admission, token boundaries, parser-facing symbol classification, legacy-supported glyph diagnostics, and rendering compatibility. Versioned reconstruction evidence preserves source references, ordered tokens, disposition accounting, status/rendering precedence, deterministic serialization, and layout reload. Focused M1 tests passed 76 tests; render pins passed 2 tests; non-server repository qualification passed 1,820 tests with 9 skips and 14 warnings; the database-dependent server population passed 12 tests against the local PostgreSQL test container. M2–M5 and domain-specific/OCR work remain unauthorized.

## 2026-11-30 — M2 mathematics and physics closure qualification

M2 authorized work is complete. The registry explicitly classifies Greek symbols and units; generic calculus/operator coverage remains source-backed; the additive physics profile records only observed units, vectors, tensor hints, uncertainty, and equation grouping; static LaTeX validation and bounded MathML projection are available without executing renderer input; and resource limits fail closed for token, node, nesting, matrix, and render-input budgets. Focused M2 qualification passed 81 tests; broader non-server qualification passed 1,824 tests with 9 skips and 14 warnings; the existing PostgreSQL server population remains 12 passed. M3–M5, chemistry, OCR, solved-problem semantics, and scientific correctness validation remain unauthorized.

## 2026-11-30 — M3 authorization

Owner authorized M3 chemistry-profile implementation after M2 closure. M4–M5 remain unauthorized; M3 must preserve the M1/M2 source-backed contracts and must not add OCR, solved-problem, or autonomous-correction behavior.

## 2026-11-30 — M3 chemistry closure qualification

M3 authorized work is complete. The chemistry profile preserves case-sensitive element identity, nested formula structure, coefficients, isotopes, charges, phases, hydrates/adducts, reaction arrows, source-backed conditions/catalysts, participant sides, source ownership, and unresolved ambiguity. Atom and charge conservation are separate versioned validation results; unbalanced source reactions are never auto-balanced or rewritten. Focused M3 qualification passed 87 tests; broader non-server qualification passed 1,830 tests with 9 skips and 14 warnings. M4–M5, OCR, solved-problem semantics, and autonomous correction remain unauthorized.

## 2026-11-30 — M4 authorization

Owner authorized M4 solved-problem graph implementation after M3 closure. M5 remains unauthorized; M4 must preserve the M1–M3 source-backed contracts and must not add autonomous solving or source correction.

## 2026-11-30 — M4 solved-problem graph closure qualification

M4 authorized work is complete. The graph preserves ordered source-backed steps, prose/equation references, observed variable/unit bindings, partial and multiple paths, unresolved missing links, and deterministic archive-compatible serialization. It does not infer steps, solve equations, correct source content, or assert mathematical/physical correctness. Focused M4 qualification passed 91 tests; broader non-server qualification passed 1,834 tests with 9 skips and 14 warnings. M5 remains unauthorized.

## 2026-11-30 — M5 authorization

Owner authorized M5 qualification after M4 closure. M5 must qualify the existing M1–M4 capabilities and failure boundaries without adding unauthorized domain behavior, autonomous solving, or source correction.

## 2026-11-30 — M6 equation fixture capture

M6 fixture capture is complete. All 247 PDFs in the owner-authorized source directory were scanned read-only. The repository fixture contains only equation/formula text plus container ownership (`flow_equation`, `table_cell`, or `box`): 1,986 unique records total. No source PDF, page number, path, or hash is included in the equation fixture. Qualification passed 24 tests and JSON validation; no production code changed.

## 2026-11-30 — M5 qualification closure

M5 authorized qualification is complete for the committed implementation. Targeted archive/consumer/failure populations passed 160 tests, the PostgreSQL server population passed 12 tests, the deterministic xdist subset passed 53 tests, and the full serial non-server qualification passed 1,834 tests with 9 skips and 14 warnings. Qualification is tied to commit `4a3391365e3fe804951f234b96dfaf03e6539249`; no production code changed during M5. Remaining gates, deployment, OCR expansion, and new domain behavior are out of scope.

## 2026-11-30 — R1–R5 remediation qualification

R1–R5 remediation is implemented and qualified in the working tree. Focused populations passed 90 chemistry/equation tests, 6 graph tests, 31 rendering/contract tests, 41 production integration tests, and 32 fixture/source-coverage tests; the full serial non-server suite passed 1,843 tests with 9 skips and 14 warnings; PostgreSQL server tests passed 12 tests; and the parallel remediation subset passed 32 tests. R6 remains open until the changes are committed and the same evidence is rerun at the exact final HEAD.

## 2026-11-30 — R6 exact-head qualification status

Exact-head qualification at `89d0881` passed 1,843 serial non-server tests, 12 PostgreSQL server tests, and 32 parallel remediation tests. R6 remains incomplete because the actual downstream renderer configuration/safety boundary and canonical/API/archive consumer integration are not independently evidenced. The review disposition remains **NOT APPROVED FOR FEATURE CLOSURE OR MERGE**.

## 2026-11-30 — Sibling canonical/API/archive verification

Sibling verification confirmed EquationItem schema/API serialization, direct SQLite EquationItem save/reload, frontend API mapping, KaTeX rendering, and focused frontend lesson-content tests (`4 passed`). The backend consumer population reached `52 passed, 2 failed`, with the remaining failure unrelated to equation persistence; the frontend full suite/build retain unrelated failures. End-to-end canonical/API/archive qualification remains incomplete.

## 2026-11-30 — Gate F final adversarial closure review

Final review disposition: **CLOSED WITH BOUNDED EXCEPTION**. F1–F7 are supported by implementation and test evidence; F4 retains the owner-approved PyMuPDF provider-materialization limitation. Native PDF processing remains OCR-independent. Implementation qualification is tied to `341b225`; later commits are documentation/evidence reconciliation only.

## 2026-11-30 — Gate E current-head qualification result

**Gate report:** `docs/chatgpt/validation/gate-e-pdf-extraction-integrity-validation-20261130.md`
**Manifest:** `verification/fixtures/phase4/pir0_20261129/gate_e_result_manifest.json`
**Disposition:** **PARTIAL/BLOCKED — local qualification and serial/xdist equivalence verified; approved-baseline and external-status evidence unavailable.**

Focused, fast/slow non-server, server, serial, and xdist populations all completed without failures. GitHub REST API status evidence returned no status records (`pending`, zero statuses/check-runs), which is recorded as no status, not pass. Historical Gate 0 evidence is explicitly non-comparable to the final working-tree population, so approved-baseline comparison remains blocked.


## 2026-11-30 — Equation handling adversarial review and design baseline

**Review:** `docs/chatgpt/reviews/equation-handling-adversarial-review-20261130.md`  
**Design:** `docs/chatgpt/designs/scientific-equation-handling-design-20261130.md`  
**Requirements:** `docs/chatgpt/implementation/scientific-equation-handling-requirements-20261130.md`  
**Reviewed branch/HEAD:** `feat/math-equation-handling` / `25afaaf08c7d7101c750af591b6b045ae55ba023` (recheck before implementation)

**Disposition:** SUBSTANTIVE GENERIC MATHEMATICAL FOUNDATION; DOMAIN-AWARE EQUATION HANDLING NOT YET QUALIFIED.

The current pipeline has geometry-aware math tokenization, a symbol registry, expression tree, LaTeX projection, source lineage, explicit unresolved statuses, and physics/worked-problem fixtures. The review identifies these planned gaps:

- EQ-001 HIGH — reaction-arrow families are incomplete/inconsistent across display admission, tokenization, parsing, and rendering.
- EQ-002 HIGH — no typed chemical formula/reaction semantics for elements, counts, coefficients, charges, phases, conditions, and participant sides.
- EQ-003 HIGH — unsupported scientific constructs rely on a narrow hard-coded glyph list; generic rendering can overstate support.
- EQ-004 HIGH — worked-problem tests prove preservation/routing, not step correctness, substitution, units, or final-answer linkage.
- EQ-005 MEDIUM — canonical output is LaTeX-first; MathML presence is not evidence of populated/validated parity.
- EQ-006 MEDIUM — table/mixed-content ownership for chemical formulas and reactions is not fully specified.
- EQ-007 MEDIUM — structural parsing is not scientific correctness validation (dimensional, atom/charge balance, algebraic equivalence).

These are review findings and proposed work, not verified defects in every input path and not implementation claims. Existing table topology, provenance, completeness, archive, and OCR-deferral invariants remain in force. No production implementation or tests were authorized by this documentation baseline. All seven items remain PLANNED pending source inventory, owner approval, implementation, and qualification.


## 2026-11-30 — Residual scientific equation handling review (EQ-R13–EQ-R19)

**Review:** `docs/chatgpt/reviews/equation-handling-residual-review-20261130.md`  
**Reviewed branch/HEAD:** `feat/math-equation-handling` / `054c2a6e2bd752003ea41fb1050a304c804c182a`  
**Implementation remediation commit reviewed:** `89d0881e4fd826f55c0446567cf141a0a7622c02`  
**Disposition:** **NOT APPROVED FOR MERGE OR FEATURE CLOSURE.**

Luna's R1–R5 remediation materially improves the implementation, but the residual adversarial review identifies seven further findings. This section supersedes earlier statements that R1–R5/R6 are fully closed for feature acceptance; historical execution/test counts remain historical reported evidence and must not be read as closure of these residual defects.

- EQ-R13 HIGH — Empty formula groups can be parsed and undermine reaction-balance validation.
- EQ-R14 HIGH — Zero hydrate-component multipliers are not consistently rejected; empty hydrate components may be silently filtered.
- EQ-R15 HIGH — Production emission creates problem graphs without establishing worked-problem boundaries.
- EQ-R16 HIGH — Production chemistry classification uses a digit-presence heuristic and misses valid formulas/ions without digits.
- EQ-R17 HIGH — Current integration tests do not establish the complete native-PDF-to-canonical production path; sibling consumer evidence needs exact-revision reconciliation.
- EQ-R18 MEDIUM — LaTeX validation checks environment names but not ordered pairing/nesting.
- EQ-R19 MEDIUM — M6 fixture and source-coverage claims are not fully enforced by automated assertions.

Dependency-ordered residual work:
1. R1a: close chemistry empty-group and hydrate-multiplier correctness (EQ-R13/R14).
2. R2/R4a: define evidence-backed worked-problem boundaries (EQ-R15).
3. R3a: validate LaTeX environment pairing/nesting (EQ-R18).
4. R4a: replace digit heuristic and establish native-to-canonical integration (EQ-R16/R17).
5. R5a: mechanically reconcile all fixture and source-coverage claims (EQ-R19).
6. R6a: qualify exact final HEAD and reconcile sibling consumer evidence.

The residual review did not independently execute tests. Counts recorded in implementation/qualification documents remain reported results, not independently rerun results. No GitHub status/workflow entries were returned for the implementation commit; no status is not a pass.

Preserve all existing constraints: native processing remains OCR-independent; no automatic chemical balancing, autonomous solving, or source correction; extraction, rendering, and scientific validation remain separate; source provenance and table ownership remain intact; and Gate F guarantees are not weakened.


## 2026-11-30 — Commit review at 8259bdc (EQ-R13–EQ-R23)

**Review:** `docs/chatgpt/reviews/equation-handling-commit-review-8259bdc-20261130.md`  
**Reviewed commit / branch HEAD:** `8259bdc721cd878ba6bb1b31cd3e6558d6a77f96`  
**Prior residual review:** `docs/chatgpt/reviews/equation-handling-residual-review-20261130.md`  
**Disposition:** **NOT APPROVED FOR MERGE OR FEATURE CLOSURE.**

The commit makes substantive progress:
- EQ-R13 and EQ-R14 parser code paths appear corrected (empty groups, empty hydrate components, and non-positive hydrate coefficients are rejected).
- EQ-R18 gains a stack check for recognized LaTeX environment begin/end tokens.
- EQ-R19 adds static fixture counts, coverage uniqueness, and processed-status assertions.
- EQ-R17 gains a synthetic public `emit_nodes(PageLayout)` chemistry reaction test.
- EQ-R16's production classifier is broadened to include multi-element, charged, and phased formulas without requiring digits.

The commit does not close the feature:
- EQ-R15 remains blocking. `block_group` is generated per layout block, and keyword substring matching does not establish source-backed worked-problem membership. Cross-block prompt/equation association and inline-equation references are not demonstrated (new EQ-R20).
- EQ-R17 remains partially addressed. The public emit test does not cover native PDF capture through canonical persistence/archive, reload, and API/Book consumers.
- EQ-R18 remains partial. Malformed `\\begin`/`\\end` command syntax not matched by the event regex may bypass stack validation (new EQ-R21).
- EQ-R13/R14 fixes have no direct new regression tests in `test_chemistry_profile.py`; EQ-R18 likewise has no new malformed/nested environment tests (new EQ-R22).
- EQ-R19 remains partial. Coverage schema/outcome reconciliation and deterministic regeneration are not established; the test hard-codes the manifest's self-reported `verification.passed == 30` (new EQ-R23).
- EQ-R16's broadened heuristic has no production regression tests for no-digit formulas/ions; neutral single-element species remain an explicit classification policy question.

**New findings:**
- EQ-R20 HIGH — Worked-problem grouping is block-scoped and lexical, fails cross-block membership, risks false positives, and omits inline equation references.
- EQ-R21 MEDIUM — Malformed LaTeX environment command syntax can evade event tokenization and be reported valid.
- EQ-R22 MEDIUM — Direct regression coverage is missing for the parser and environment-validator fixes.
- EQ-R23 MEDIUM — M6 fixture evidence remains partly self-reported and lacks reproducible deterministic regeneration.

**Qualification:** Repository documentation reports serial non-server 1,845 passed / 9 skipped / 14 warnings, PostgreSQL 12 passed, and fixture-focused count 30. These are reported results; they were not independently rerun in this review. GitHub returned no combined status entries and no workflow runs for `8259bdc`. The serial run is described as residual working-tree evidence, not an explicit post-commit exact-HEAD rerun; no parallel result for this commit was established. Local DB stamping at Alembic `lp007` is not proof of clean-database migration-chain reproducibility.

**Required next phases:** (1) source-backed cross-block problem graph semantics and inline math references; (2) direct parser/LaTeX regression tests; (3) malformed LaTeX command rejection; (4) full native-to-canonical/archive/API integration; (5) deterministic M6 regeneration and coverage schema/outcome validation; (6) exact-HEAD serial, server, parallel, and sibling consumer qualification.

This entry supersedes any implication in the prior EQ-R13–EQ-R19 review that the listed code fixes alone would be sufficient for feature closure. Preserve OCR deferral, no-auto-balancing, no-autonomous-solving, no-source-correction, provenance/table ownership, and all Gate F guarantees.

## 2026-11-30 — EQ-R20–EQ-R23 remediation execution

The authorized follow-up implementation replaces lexical per-block problem grouping with explicit source-backed example/problem/solution boundaries, supports cross-block and same-block marked examples, and preserves inline equation references. It adds direct chemistry and LaTeX regressions, conservative production chemistry classification cases, a native-PDF public-path canonical/archive reload test, and M6 coverage schema/outcome plus SHA-256 reconciliation. The focused remediation population passed 112 tests; serial exact-working-tree qualification passed 1,855 non-server tests with 9 skips and 14 warnings, and PostgreSQL qualification passed 12 tests. Parallel qualification was intentionally excluded by owner direction; sibling-consumer reconciliation and final closure remain pending.

Parallel qualification subsequently ran as the sole supplementary full-suite mode and passed 1,855 tests with 9 skips and 129 warnings in 140.08 seconds. Its pass/skip counts match serial qualification; no duplicate serial run was performed.

## 2026-11-30 — Final residual qualification at f9cd657

The final production implementation HEAD `f9cd657` passed 45 focused tests, 1,856 serial non-server tests with 9 skips and 14 warnings, 1,856 supplementary parallel tests with 9 skips and 129 warnings, and 12 PostgreSQL server tests. Sibling backend `eb094c3f` passed 38 targeted tests with 4 warnings; sibling frontend `734ce2f6` passed 45 tests and its production build. The native integration test now proves reaction chemistry metadata, unbalanced-reaction non-correction, ordinary/inline/unsupported content preservation, worked-problem graph references, canonical reload, and archive reload. The authorized source directory contains all 247 PDF-signature files and all coverage paths exist; M6 artifact integrity and source-population coverage are verified, but byte-level fixture regeneration remains blocked because the original generation algorithm is absent. Final disposition is NOT READY — REMAINING FINDINGS.

The recursive source scan found 247 PDF-signature files and 2,876 pages, reconciling the previous filename-suffix counting error. EQ-R23 remains blocked only for deterministic fixture regeneration, not for source-population availability.

## 2026-11-30 — EQ-R24–EQ-R26 remediation

Canonical reload assertions now compare scientific metadata and problem graphs semantically after model serialization; the page-boundary test follows production page order; and the PostgreSQL report command uses `LOCAL_TEST_DATABASE_URL` without credential-shaped URLs. The new test/documentation HEAD is `1eb6a24`. EQ-R23 remains OPEN/BLOCKED.

## 2026-11-30 — Repository-local M6 corpus and generator reconstruction

All 247 source PDFs were identified by file signature, and one deterministic equation-bearing page per source was copied into `tests/unit/fixtures/pdfs/m6_source_pages_20261130/` with anonymized local IDs. `scripts/prepare_m6_local_fixture.py` and `scripts/regenerate_m6_local_fixture.py` provide a repository-local workflow. The reconstructed generator produced 2,443 candidate records versus the historical 1,986 records, so the historical fixture was not replaced and EQ-R23 remains OPEN/BLOCKED pending algorithm reconciliation.

## 2026-11-30 — Categorized replacement equation corpus

The historical M6 qualification remains dropped and its 1,986-record fixture remains unchanged. A separate generator, `scripts/generate_equation_corpus.py`, scans the committed 247 local page fixtures and emits 1,601 records from 211 candidate-bearing pages across eight categories: calculus, equality/relation, fraction, inequality, reaction, symbolic expression, trigonometric, and vector. Local source/page/line provenance and exact regeneration are tested in `tests/unit/test_generated_equation_corpus.py`.

## 2026-12-02 — Book creation adversarial review captured

**Review:** `docs/chatgpt/reviews/book-creation-adversarial-review-20261202.md`
**Design direction:** `docs/chatgpt/designs/canonical-book-domain-and-assembly-architecture.md`
**Remediation proposal:** `docs/chatgpt/implementation/book-creation-remediation-plan.md`
**Validation proposal:** `docs/chatgpt/validation/book-creation-validation-plan.md`

### Review disposition

The book creation implementation has a useful asynchronous separation between document processing and book assembly, but the current domain model and assembly strategy conflate source-document structure, semantic book structure, learning-unit structure, and study-plan progression.

The disposition is **REQUIRES ARCHITECTURAL REMEDIATION**. This is a review conclusion, not implementation authorization.

### Findings recorded

| ID | Severity | Area | Finding |
|---|---|---|---|
| P1 | P0 | Assembly | Page-first segmentation is used as proxy for semantic structure |
| P2 | P0 | Assembly | Heading classification relies too heavily on keywords/levels and retains only first chapter/lesson heading per page |
| P3 | P1 | Ownership | Minimum two-node requirement can reject valid single-node units |
| P4 | P0 | Ownership | Partial unit coverage can create artificial residual lessons and broken continuity |
| P5 | P0 | Mapping | Ambiguous source overlap can be followed by order-based fallback mapping |
| P6 | P0 | Content | Exercises and other semantic types can be downgraded to generic text |
| P7 | P1 | Assets | Image item can have empty data; base64-in-JSON can duplicate large assets |
| P8 | P1 | Traceability | No general content relationship contract for cross-node/page content |
| P9 | P1 | Normalization | Page-chrome removal contains document/publisher-specific patterns |
| S1 | P0 | Domain | No first-class sections/subsections/parts in book hierarchy |
| S2 | P0 | Domain | BookLesson conflates book structure with study-plan structure |
| S3 | P0 | Domain | Physical source pages are children of lessons |
| S4 | P1 | Domain | First-class learning components and content relationships are incomplete |
| S5 | P0 | Validation | Permissive defaults and chapter-only check allow incomplete structures |
| D1 | P1 | Persistence | Full hierarchy replacement risks unstable student-facing references |
| D2 | P0 | Hydration | Unknown content types can be silently dropped |
| D3 | P2 | Persistence | Excessive flushes during hierarchical persistence |
| D4 | P2 | Retrieval | Some retrieval paths risk query amplification |
| D5 | P1 | Operations | Process-local lock does not establish cross-worker job exclusivity |
| D6 | P0 | Lifecycle | Book existence/assembly/structural validity/learning readiness are conflated |
| A1 | P2 | Navigation | No first-class generated table-of-contents contract |
| A2 | P1 | Provenance | Incomplete versioned reproducibility manifest |
| A3 | P1 | Operations | Downstream agent process can be enqueued without explicit readiness gate |
| A4 | P0 | Domain | Source fidelity and educational transformation are not separated |

### Required interpretation

- The review is based on inspected main-path implementation and related domain/persistence/integrity components.
- Exhaustive test, renderer, API-consumer, schema-impact, and runtime reproduction work remains outstanding.
- Findings are review recommendations, not implementation authorization.
- Do not begin schema migrations, API/renderer changes, compatibility branches, or source changes without explicit owner authorization.
- The design and remediation documents are proposals; acceptance of the review does not imply approval to implement.
- Keep the engineering recommendations ledger synchronized with status and evidence.

### Recommended next action

Complete Phase 0 read-only inventory and obtain owner approval of the target domain contracts before authorizing implementation phases.

## 2026-12-01 — Current-head book creation Phase 0 audit

**Inventory:** `docs/chatgpt/validation/book-creation-phase0-current-head-inventory-20261201.md`
**Reviewed revision:** `feat/book-redesign` at `4cba83718706c08e3b255ccb355f7f95c92ee512`

The initial adversarial review was checked against the current source. Nineteen of 24 findings are confirmed; P1, P2, P8, D4, and D6 are partially confirmed. No finding is closed. The code has reliable LearningUnit-boundary handling and persisted Study Plan integrity diagnostics, but retains page/heading fallback, no complete source disposition, semantic content loss, unstable hierarchy IDs, non-atomic BookProcess claiming, and inconsistent readiness enforcement across both creation paths.

The configured non-server baseline is 1,818 passed, 6 skipped, 79 deselected, 1 failed, and 14 warnings. The reproducible failure is the existing `a2_p06` render pin (`form_area` emitted versus pinned `paragraph`); OCR model resolution failed in the same execution, but causality is not established. No code or test changes were made. Server-marked database tests and external clients were not inspected/executed because target data safety and external scope are unconfirmed.

The Phase 0 disposition is **PARTIAL/BLOCKED** at the owner-approval boundary. The canonical hierarchy transition, stable identity/student-reference policy, readiness dimensions, external consumer scope, and safe server-test database require owner direction before consequential Phase 1 work. The current prompt explicitly supersedes the earlier warning-only order-fallback rule for readiness: degraded order-only mappings must not satisfy learning readiness; this requirement is recorded but not implemented. The original review/design/remediation/validation documents remain separate and the design remains conceptual; no implementation or qualification is claimed.

### Owner scope update — Phase 0 closed for the authorized scope

The owner confirmed one external consumer, authorized the PostgreSQL Docker instance for server tests, and stated that existing Book data needs no migration. A new empty `book_redesign_test` database was used; the existing populated test database was preserved. The server test population passed `12 passed` in 6.25 seconds. Phase 0 is **COMPLETE** for repository-local discovery and the owner-bounded single-consumer scope; B1–B6 remain `NOT_RUN`, and the default non-server baseline retains the `a2_p06` render-pin failure.

The owner requested persistent connection settings for later runs. They are stored in ignored `.env.book_redesign` with restrictive file permissions; no connection URL or secret is reproduced in this ledger. Subsequent processes must explicitly load that nonstandard environment file.

The Phase 1 domain contract is documented in `docs/chatgpt/designs/canonical-book-domain-and-assembly-architecture.md` §13. It selects revisioned semantic nodes, explicit source dispositions, typed content references, many-to-many LearningUnit mappings, source-node asset references, and revision-specific readiness. No implementation or B1–B6 qualification is claimed yet.

## 2026-12-02 — D1–D6 owner decision brief — PROPOSED, OWNER CONFIRMATION PENDING

**Repository baseline:** HEAD `d17594b1ba7f75a0b5284bb750332704ee1821dd`, equal to `origin/feat/book-redesign`; working tree clean at inspection. The focused Phase 2 population passed 70 tests with one strict xfail and one warning. P2-05 and P2-12 remain BLOCKED. This brief contains recommendations only; the owner-preferred directions in the prompt are not treated as final approval.

### Current repository facts used for all six recommendations

- `CanonicalDocument`/`lp_documents` are source-document identities with file/transport metadata. No `LearningResource` identity or educational resource-kind classifier is present.
- Document IDs derive from source path/URL, and `DocumentProcessingRun`, source snapshots, LearningUnit identities, StudyPlans, Book rows, and Book revisions are document-scoped.
- `BookRow.document_id` is unique; `BookRevisionManifest` contains one `source_document_id`. BookShelf can group course documents but does not state that they comprise one educational work or one continuous book.
- `LearningUnitIdentity` and `StudyPlanRow` are document-scoped. LearningUnit node references do not qualify an anchor with a second document ID.
- `DocumentPersister._persist_outputs()` queues BookProcess for each complete document; `BookPipeline.run()` and pagewise `attach_completed_units()` invoke `BookAssembler`. `DocumentProcessingRunArtifactRow` permits a null Book tuple, but a general optional-Book routing gate is not implemented.
- `BookReadinessAssessment` requires a BookRevision and is keyed to the exact run/Book/StudyPlan/unit-set/rules context. It cannot certify non-Book resource usability.
- `BookStructureType.PART` exists, but `_TYPE_DEPTH[PART]` is zero and accepted heading planning asserts a numeric reliable level. `BookRevision` validates a BOOK root and referential/coverage invariants, not a PART parent/child matrix.
- Candidate/source preflight exists, but the assembler has no distinct post-candidate reconciliation pass. `_ordered_nodes()`/`_collect()` deduplicate on node UUID before preflight, and current validators do not prove all content blocks/source occurrences have exactly one appropriate disposition/owner mapping.

### D1 — Learning-resource identity and source-document membership

**Alternatives:** (1) resource equals one document; (2) resource contains multiple documents via one-to-many membership; (3) a collection groups independent resources; (4) explicit many-to-many resource/document membership with optional source-node scope.

**Recommendation:** Separate stable resource identity, immutable resource revision, source-document identity, document run/snapshot, and Book projection identity. Prefer explicit M:N membership edges that pin exact source snapshots and never imply continuity, order, or hierarchy. Start with whole snapshots only; defer node-range membership and collection models until a product requirement exists. A document shared across resources requires explicit owner-approved membership; do not infer it from titles, transient envelopes, or shelf membership.

**Consequences/tests:** Resource and resource-revision IDs must be stable and must not derive from path, title, document, Book, or LearningUnit IDs. Membership changes create a new resource revision; each edge pins exact document/run/snapshot. Qualify multiple snapshots per resource, explicit reuse of one snapshot, reprocessing without historical redirect, and no inferred composition order. Existing Book manifests and LearningUnit source references are single-document; API/client impact and migration/backfill need separate approval.

**Owner confirmation:** M:N cardinality, explicit reuse of a whole source snapshot, whether source-range membership is required now (recommend no), whether any composite-resource order is explicit content, and collection scope (recommend defer).

### D2 — Classification authority and provenance

**Alternatives:** (1) explicit owner/user classification; (2) trusted upstream classification with override; (3) automated classification is authoritative; (4) explicit/trusted authority plus automated candidates.

**Recommendation:** Option 4. Owner assertions or trusted upstream claims are authoritative only under a declared trust policy. Automated classification remains a versioned candidate with evidence/confidence until accepted. Conflicts stay unresolved; reclassification affects a future resource revision and does not rewrite history. Do not infer educational role from file type, source transport, title, page count, TOC, heading patterns, or parser success; do not add a closed local enum before owner-approved vocabulary.

**Consequences/tests:** Retain authority source, actor/provider, classifier/rules version, evidence, and decision provenance. Test explicit/upstream agreement, override, automation candidate accepted/rejected, conflict, and reclassification while preserving prior revisions. New metadata/persistence/API design needs approval.

**Owner confirmation:** Trusted source list, accepting/override roles, controlled vocabulary, and whether classification change creates a resource revision.

### D3 — Optional Book projection and routing

**Alternatives:** (1) Book mandatory; (2) accepted Book classification triggers Book; (3) explicit request triggers Book; (4) optional projection triggered by accepted classification or explicit request.

**Recommendation:** Option 4. Source processing and exact snapshot preservation complete independently. Accepted authoritative Book classification may trigger a published projection only if owner policy enables it; an authorized explicit request may trigger Book analysis. Unknown, conflicting, or accepted non-Book classifications do not auto-enqueue Book work. Provisional diagnostics cannot publish or enqueue agents. Projection failure does not invalidate source processing.

**Consequences/tests:** Change would affect `DocumentPersister`, `BookProcessRepository`/poller, `BookPipeline`, direct `structure.attach_book`, pagewise attach, run artifacts, agent enqueue/workers, and API/client semantics. Test no-Book source completion, explicit/accepted Book triggers, no automatic unknown/conflicting route, projection failure after successful source snapshot, and provisional refusal by agents. For a future multi-document resource, the input boundary is a resource revision. These routing/API changes require approval.

**Owner confirmation:** Accepted Book auto-trigger default, explicit-request policy/roles, unknown/conflicting default (recommend no automatic projection), provisional output policy, and source publication after Book failure.

### D4 — Minimal resource-neutral StudyPlan attachments

**Current facts:** Existing StudyPlan Lessons are ordered and reference a LearningUnit; StudyPlan versions are keyed to `document_id`; the API has no material attachment list or status. Exact immutable CanonicalSourceSnapshots and BookRevisions exist. Canonical source documents support typed Note/Paragraph/Exercise/Figure nodes. No `StudyMaterialAttachment` or teacher-authored content API exists. `delete_document_cascade()` deletes plan history but has no current caller.

**Alternatives:** (1) Book-only material (fails scope); (2) add a new plan/course owner and generic resource framework (unnecessary for initial change); (3) put arbitrary payloads in Lesson metadata (weak integrity); (4) attach exact existing source snapshots or Book revisions while keeping current plan key/API (recommend).

**Recommendation:** Add a minimal immutable attachment relation per StudyPlanVersion/LearningUnit occurrence. Keep `StudyPlanRow.document_id` as provenance/API anchor. Support whole exact BookRevision; Book structure/content selection by exact revision plus stable key; whole exact CanonicalSourceSnapshot; and exact canonical node selection when the UUID exists in that snapshot. PDFs, worksheets, teacher notes, and images/diagrams use existing canonical documents and typed nodes/snapshots. Reuse CanonicalDocument for teacher notes; no teacher-authoring subsystem. Allow multiple attachments per unit and reuse across units, with explicit order. Do not add media time ranges, external sources, arbitrary ranges, generalized selection language, new plan owner, role taxonomy unless needed, generalized readiness, or workflow-assessment infrastructure.

Target or teacher-note changes create a new StudyPlanVersion and affect `_semantic_fingerprint()`. Reprocessing never retargets an old attachment. Keep the existing document route and expose read-only `published` status derived from the run artifact pointer; add no draft/status workflow. Validate exact target/selector and target-level owner access; initial policy is same-owner only. Preserve existing Book plans and `BookReadinessAssessment` semantics.

**Consequences/tests:** Add attachment persistence/API projection and fingerprint coverage; ensure every attachment target owner is checked, not just the plan `doc_id`. Preserve prior plans and attachments; do not use `delete_document_cascade()` for reprocessing. Test the ten D4 acceptance criteria in validation plan §8.7: no-Book plan; mixed Book section/teacher note; multiple non-Book sources; reuse; exact Book key/source node selection; invalid/stale/foreign refs; teacher edits and reprocessing history; existing Book plan compatibility; Book-specific readiness; no added LMS/readiness framework. No implementation or migration is authorized.

**Owner confirmation:** Plan may span resources; multiple attachments/reuse; initial resource and selector list; exact-node selection for non-Book versus whole-only; reuse canonical snapshot for teacher notes; attachment edits create a new version; status derived from current pointer; ordering/role need; same-owner access; retain `document_id` as plan anchor.

### D5 — PART hierarchy and direct content

**Alternatives:** (1) nested PARTs with arbitrary children/content; (2) non-nested grouping-only PARTs with Chapter children; (3) non-nested PARTs with Chapters plus source-backed direct content.

**Recommendation:** Non-nested PART under BOOK with CHAPTER children; direct BOOK chapters remain valid, and mixed direct chapters/PARTs require source evidence. Direct PART content is allowed only as explicit typed `BookContentReference` with exact source lineage. Content-bearing PART needs a source-backed Chapter or approved direct content; childless candidates remain unresolved/degraded. PART is a semantic type, never a numeric heading depth. Non-Book resources do not receive PART nodes.

**Consequences/tests:** The xfail remains strict until P2-05 is authorized and fixed. Its current fixture has no child; if D5 confirms minimum cardinality, keep the exact no-level case but add a source-backed Chapter and a separate childless/unresolved case. Test parent/child types, sibling order, direct Book Chapter, mixed siblings with evidence, direct content, conflicts, and non-Book text named “Part I”. No migration is expected if current type/parent/order fields suffice.

**Owner confirmation:** Non-nested rule, direct-content allowance, minimum child cardinality, and mixed direct Chapter/PART siblings.

### D6 — Independent P2-05 and P2-12 production authorization

**Recommendation:** Authorize each fix separately. P2-05 is limited to semantic PART candidate/parent planning, model parent-child validation, and focused tests. P2-12 is limited to a distinct post-candidate reconciliation/cardinality stage, final source/content/owner validation, and focused tests. Do not bundle a general BookAssembler rewrite, resource classifier, pipeline routing, API, or resource schema into either fix. D1–D4 decisions are not prerequisites for these Book-boundary fixes.

**P2-05 proposed files/symbols:** `src/learning_platform/stages/book_assembler/assembler.py` (`_TYPE_DEPTH`, `_HeadingAnalysis`, `_plan_heading_candidates`, `_analyze_heading`); `src/learning_platform/models/book.py` (`BookRevision.validate_revision_contract` and a parent/child type validator if required); `tests/unit/test_book_structure_phase2.py`, `tests/unit/test_book_domain_models.py`, and existing boundary regressions.

**P2-12 proposed files/symbols:** `src/learning_platform/stages/book_assembler/assembler.py` (`assemble`, `_ordered_nodes`/`_collect`, `_preflight_source_inventory`, new distinct reconciliation function); `src/learning_platform/models/book.py` (`BookSourceDisposition`, `BookRevision.validate_revision_contract`, `BookValidationReport`); `src/learning_platform/services/book_revision_readiness.py` only if reconciled findings must gate readiness; tests in structure, domain, and readiness suites.

**Authorization state:** Decision brief and test specifications are authorized; production changes are not. Existing source-deduplication behavior must be checked before claiming duplicate source-occurrence detection. Existing reports/dispositions should be reused unless an approved acceptance fact cannot be represented without a schema change.

## 2026-12-02 — D1–D6 adversarial package revision — PROPOSED, OWNER CONFIRMATION PENDING

**Current-task baseline:** HEAD remains `d17594b1ba7f75a0b5284bb750332704ee1821dd`, matching `origin/feat/book-redesign`. Unlike the earlier baseline record above, the working tree was already dirty at this task's start in seven documentation files; these were preserved and revised in place. No production code, tests, ORM/schema, migration, API behavior, or database was changed.

**D4 scope correction:** The previous broader material-attachment proposal included new plan ownership, external resources, media ranges, generalized selectors, and workflow readiness. The current owner scope excludes those additions. The minimal proposed attachment targets only exact existing `CanonicalSourceSnapshot` or `BookRevision`, with whole-target references or stable Book keys/exact source-node UUIDs; teacher notes reuse typed canonical document content/snapshots. Keep current document-keyed plan route, verify target owner, include attachments in plan fingerprints, and preserve append-only history. Existing milestones/checkpoints remain unchanged for compatibility. No ResourceReady or workflow assessment is proposed.

**Cross-decision package:** Architecture §15–§16 now contains D1–D6 field-level decision contracts, entity and lifecycle Mermaid diagrams, repository impact inventory, migration/rollout implications, cross-decision analysis, and owner decision register. Review §15 records current-head paths and contradiction resolutions. Validation §§8.6–8.9 records P2-05/P2-12 specifications, D1–D4 proposed test matrices, and current-task test evidence. P2-05/P2-12 remain BLOCKED; the strict PART xfail remains strict. D1–D5 remain proposals; no implementation authorization was inferred.

**Validation evidence:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book_structure_phase2.py tests/unit/test_book_assembler_boundaries.py tests/unit/test_book_domain_models.py tests/unit/test_book_revision_readiness.py` completed with `70 passed, 1 xfailed, 1 warning` in 0.43 seconds. The xfail is P2-05. Raw `git diff --check` passed. This does not execute or qualify proposed D1–D5 behavior, P2-12 reconciliation, the full default suite, or overall B1–B6. No commit or push was made.

## Owner disposition of D1–D6 — 2026-12-02

This dated owner decision index supersedes earlier OPEN proposal entries. Preserve those entries as historical context; their former status is not current.

| Decision | Owner disposition | Implementation status |
|---|---|---|
| D1 | APPROVED. Distinct resource/revision, source document, run, snapshot, optional Book identities. Explicit many-to-many membership pins exact whole snapshots initially; reuse allowed; explicit order only for ordered composition; defer ranges and collections. | NOT_STARTED; no resource/membership persistence claimed. |
| D2 | APPROVED. Owner classification authoritative; upstream only under explicit trust policy; automated results are versioned candidates until accepted. Preserve provenance/conflicts/history; no closed enum or last-write-wins. | NOT_STARTED; no classification policy/model claimed. |
| D3 | APPROVED. Book projection only from accepted authoritative BOOK classification or authorized explicit request. Unknown/conflicting/non-Book/candidate-only do not auto-project. Source snapshot publication independent of Book failure. All queued/direct/pagewise paths share policy; Book readiness remains mandatory downstream. | NOT_STARTED; current path audit still identifies missing shared gate. |
| D4 | APPROVED. Minimal resource-neutral StudyPlan; multiple attachments per unit and material reuse; exact snapshot/BookRevision pinning; whole target first; stable existing selections only; teacher notes through canonical document ingestion; document_id retained as initial anchor; same-owner access. No LMS/authoring/media/external-resource/generalized selector/readiness/ResourceReady. | NOT_STARTED; implementation not authorized by this package. |
| D5 | APPROVED. Non-nested PART under BOOK with one or more CHAPTER children; direct BOOK chapters valid; mixed siblings only with evidence; no numeric depth; childless PART unresolved/degraded; no direct PART content initially. | P2-05 authorized and verified separately in validation §9.5. |
| D6 | BOTH AUTHORIZED INDEPENDENTLY. P2-05 candidate/parent planning; P2-12 occurrence-first reconciliation. | AUTHORIZED and independently verified in validation §§9.5–9.6. |

D1–D5 approval does not imply implementation, migration, deployment, or qualification. P2-05 and P2-12 are the only production implementation items authorized by this package; their implementation and independent test evidence are recorded in the following dated section. D4 is deliberately minimal: make StudyPlan resource-neutral, not feature-complete. Keep BookReadinessAssessment Book-specific; no ResourceReady. Record future status with branch, commit, exact commands, and evidence.

## P2-05 and P2-12 implementation verification — 2026-12-02

**Baseline:** `fb36beb3bedbcb75b3a9fd6a25fb8206561dbc30` (`docs: finalize D1-D6 owner decisions and P2 authorizations`), clean and equal to `origin/feat/book-redesign` before work. Current-head source inspection confirmed the P2-05 numeric-level assertion/no PART hierarchy validation and the P2-12 UUID deduplication before disposition preflight/no distinct reconciliation pass. Evidence and limits are itemized in validation plan §§9.4–9.7.

**P2-05 — VERIFIED independently:** semantic PART planning no longer assigns numeric depth; exact source-anchored PART requires a source/TOC-indented CHAPTER child and remains a direct BOOK child; childless/nested candidates stay unresolved. Domain validation enforces non-nesting, one or more CHAPTER children, no direct PART content, and evidence for mixed direct BOOK PART/CHAPTER siblings. The original no-level regression assertions were preserved, the fixture now has a supported Chapter, and only the obsolete strict-xfail marker was removed after the exact behavior passed, per explicit user direction. A separate childless case remains.

**P2-12 — VERIFIED independently:** unique source-node object occurrences are enumerated before UUID ordering/deduplication; repeated appearances of the same object in flat/nested representations count once; distinct objects sharing a UUID fail explicitly. The post-candidate reconciliation validates exact disposition coverage, source/content/structure ownership and references, aliases/shared references, and LearningUnit targets/mappings. Existing `BookValidationReport` records deterministic conservation and degraded/unresolved findings; no persistence schema or migration was added.

**Focused evidence:** P2-05 selection in validation §9.5 — `6 passed, 1 warning`; P2-12 selection in §9.6 — `6 passed, 1 warning`. **Relevant regression:** `snip env PYTHONPATH=src .venv/bin/pytest -o addopts= -q tests/unit/test_book*.py` — `115 passed, 1 warning in 2.91s`. Ruff lint passed. An initial P2-12 test run failed because the new report invocation omitted `mapping_inventory`; the wiring was corrected, then the five-test rerun and final six-test selection passed. No full default-suite/B1–B6 qualification, migration, database operation, commit, or push is claimed. D1–D4 implementation remains unauthorized.


## Owner architecture correction — Learning Resource v1 precedes Book integration (2026-12-02)

This owner direction supersedes the Book-coupled portions of the earlier D1–D3 proposals for the Learning Resource v1 workstream. Preserve the historical D1–D6 entries as decision history; do not treat their former Book linkage/classification/projection proposals as instructions for Learning Resource implementation.

- **Learning Resource boundary:** one LearningResource represents one independently identifiable educational material. In v1 it has at most one CanonicalDocument. Each ResourceRevision pins exactly one immutable CanonicalSourceSnapshot and its exact processing run.
- **Course boundary:** Course aggregates independent LearningResources through CourseLearningResource. Course-specific role/order is on that association, never on LearningResource or ResourceRevision.
- **Classification boundary:** v1 includes descriptive owner-maintained metadata/tags and inventory. It does not include an authority-bearing classification assertion model, Book/NOT_BOOK vocabulary, trusted-provider policy, or automated classification workflow.
- **Book boundary:** no Book projection table/service, BookProcess extension, BookRevision linkage, BookReadinessAssessment change, Book pipeline routing, or downstream-agent gate is part of Learning Resource v1. The prior D1 optional BookRevision linkage and D2/D3 Book-classification/projection policy are deferred.
- **Sequence:** first finalize, implement, and independently verify Learning Resource v1. Only then create a separate Learning Resource–Book Integration Design that consumes the completed resource/revision/document/run/snapshot identities. It must not feed Book-specific assumptions back into Learning Resource ownership, metadata, or lifecycle.

The canonical implementation design is `docs/chatgpt/designs/learning_resource_design.md`. This is a documentation/decision update only; no production code, schema, migrations, tests, or runtime behavior were changed or verified by this update.


## 2026-12-02 — Learning Resource implementation split into two phases

Owner authorized Phase 1 implementation on `feat/learning_resource_design` with one commit and specified migration filename `lp015_learning_resources.py`.

- **Phase 1:** independent Learning Resource domain/persistence foundation, Course association persistence, repositories, internal services, migration, and focused tests. No unauthenticated HTTP surface and no authorization claims.
- **Phase 2:** authoritative identity bridge, Resource/Course access policies, authenticated APIs, host integration, source upload/processing integration, and publication-hook integration.
- Learning Platform does not currently own authentication/authorization. Internal Phase 1 services are trusted-call-only; persisted actor-subject fields are audit/ownership data, not caller authorization.
- Do not equate string `owner_sub` with numeric `CourseRow.owner_id`. Phase 2 must fail closed until the authoritative mapping exists.
- Migration revision `lp015` follows `lp013`; no inferred backfill.
- Book integration and all Book pipeline changes remain out of scope.

Canonical design: `docs/chatgpt/designs/learning_resource_design.md`.


## 2026-12-04 — Phase A: LP-owned organization authorization

The owner authorizes Phase A implementation on `feat/learning_resource_design`. The organization is the business ownership boundary; Learning Resources and LP Courses belong to an organization, while creator/uploader/processor/publisher identities are provenance only. LP owns canonical principals, external identity mappings, organizations, memberships, groups, role and permission catalogs, and direct/group role assignments. Effective permissions are additive and organization-scoped; no deny rules or Student model are introduced.

Canonical design: `docs/chatgpt/designs/learning_platform_organization_authorization_design.md`. Adversarial findings PA-01–PA-09: `docs/chatgpt/reviews/learning_platform_phaseA_organization_authorization_design_review_20261204.md`.

Disposition:
- PA-01 through PA-09 are OPEN until implemented and verified.
- Unscoped legacy Course/Resource records remain preserved and inaccessible; no owner or organization inference/backfill.
- Course–Resource association must be same-organization in both service and database.
- Session role/permission JSON is not authorization authority; current LP persistence is consulted for every protected request.
- `document.reprocess` is added to the LP permission vocabulary; processing/reprocessing lifecycle enforcement remains Phase B.
- Phase B Resource-parented upload, processing, reprocessing, publication, and ResourceRevision work is explicitly excluded.
- Delivery order: documentation commits first; small source/test commits next; independent diff review and evidence-based verification after each increment. No merge/deployment or host repository changes.


## 2026-12-04 — Phase A implementation execution correction

The owner reconfirmed that Phase A implementation is already authorized on `feat/learning_resource_design`; the existing approved design and adversarial review are the normative basis. Do not add another approval gate or create/use the typo branch. Source changes are being delivered in bounded increments with exact-head updates and no merge/deployment.

Current source increment addresses canonical LP identity/authorization persistence, live additive permission evaluation, organization scope for Courses and Learning Resources, and same-organization Course–Resource integrity. PA-01–PA-09 remain OPEN until implementation and validation evidence close them. No tests are claimed as executed in the authoring environment.


## 2026-12-04 — A1–A3 persistence implementation and static review

A1–A3 source increments are present on `feat/learning_resource_design`, through migration `lp024`. Principal/identity, organization/membership, LP permission catalog, organization-local groups, group membership, and direct/group role assignment persistence are implemented. The approved Instructor mapping contains the 12 Course/Resource/document lifecycle permissions and excludes organization administration. No principal is automatically added to the Admins group.

The A1–A3 static review is `docs/chatgpt/reviews/learning_platform_phaseA_a1_a3_persistence_review_20261204.md`. Open findings: role revocation currently deletes assignment evidence; organization status actor provenance is not persisted; transactional last-administrator protection is not yet designed/implemented; Organization Administrator's all-15-permission mapping needs separate confirmation; and runtime test/PostgreSQL migration evidence is absent.

A4 request-level authorization and A5–A8 Course/Resource scope, association integrity, legacy document fail-closed corrections, and integrated acceptance remain unimplemented. No tests or migrations are claimed as executed by ChatGPT. Continue with small commits; no merge/deployment or Phase B work.


## 2026-12-04 — A3 review delta: role revocation and organization actor provenance

Follow-up static inspection on `feat/learning_resource_design` at `d4a12810d7c07b637c764dc074b3a502c62d0c9d` confirms:
- Role assignment revocation now preserves the assignment row, revoker principal, and timestamp; reassignment reactivates the same row. `lp025`.
- Organization status transitions now persist the updating principal. `lp026`.

The remaining A3 security design gate is last-administrator protection. Canonical Section 12 specifies an organization-row lock, transactional after-mutation invariant (`organization.manage_members` retained by at least one active member), and a trusted-only first-admin bootstrap path. This needs owner approval before implementation. The all-15 Organization Administrator permission mapping also needs separate confirmation; Instructor's 12-permission mapping is approved.

Review delta: `docs/chatgpt/reviews/learning_platform_phaseA_a1_a3_review_delta_20261204.md`. Runtime tests and PostgreSQL migrations remain unexecuted.


## 2026-12-04 — Phase A final reconciliation and certification

**Tested source commit:** `a72a4259ff1297168e35ff9aebacebae31123982` on `feat/learning_resource_design`; Luna reported a clean working tree, Ruff all checks passed, and the documented focused Phase A pytest population passed **102 tests with 1 existing FastMCP fallback warning in 29.14s**. The ORM test file also separately passed 43 tests with 1 warning. PostgreSQL 16.15 migration upgrade/downgrade/re-upgrade evidence was executed at `53fb394`; migration files are unchanged at the tested commit. A separate PostgreSQL last-administrator concurrency test was reported as 1 passed in 1.14s.

**Final disposition:** PA-01–PA-14 are reconciled in `docs/learning_platform_Arch_Eng_Recommendations.md`. Phase A is **CERTIFIED for the development-scope implementation** at `a72a425`. The certification is not production-release, merge, deployment, or production-migration approval.

**PA-12 qualification:** Last-administrator demotion protection is implemented and validated. No in-repository first-administrator bootstrap operation exists; there is no automatic or self-service administrator grant. Initial administrator provisioning is an external trusted operational responsibility and must happen atomically before an organization is used. If the owner requires LP to implement that operation, reopen PA-12 and the certification decision.

**Phase B remains NOT AUTHORIZED / NOT STARTED.** Resource-parented upload, processing/reprocessing orchestration, publication, and ResourceRevision writes remain excluded.

## 2026-12-05 — CanonicalDocument readiness must include scan-to-emit behavior and EC-09

**Context:** The owner clarified that the ongoing PyMuPDF entry-point, table-cell, paragraph, equation, recursion and specialization discussion is part of finalizing CanonicalDocument requirements. It is not a separate architecture exercise. The existing scan-to-emit pipeline is materially better than the earlier DocLoop/parser2 attempt, but it remains insufficiently accurate and generic across all relevant situations.

### Owner-confirmed direction

- Preserve PDF layout extraction accuracy from PyMuPDF as a non-negotiable baseline.
- The initial PyMuPDF capture supplies the immutable source template/mould; do not perform a second capture pass solely to create it.
- Preserve what PyMuPDF tells the application and captures: original source addresses, full-length span observations, character boundaries/locations and geometry. Do not couple canonical domain types to PyMuPDF classes.
- Keep immutable source observations separate from the pipeline's evolving working interpretation. Source address and current/logical location are distinct; the detailed schema is not yet decided.
- Final emission is constrained by the source mould. Any change in structure, order or placement must be justified and traceable.
- PyMuPDF structural observations establish processing entry points and ownership, not infallible semantic labels.
- Apply a common processing model with context-aware specialization: bounded table cells, paragraphs and other relevant units can invoke applicable content recognition while retaining specialized table/math/figure/list ownership.
- Delegation and recursion must be explicitly bounded, with permitted nesting, ownership, resource/depth limits and termination conditions.
- A paragraph containing inline equations remains a paragraph with ordered mixed content and retained mathematical identity. A paragraph without equations remains a paragraph with a different content composition.
- Existing rich table-cell processing must be preserved. Equation handling is already inadequate and is materially worse inside table cells. Reconcile table-cell math with general mathematical recognition without losing cell ownership or topology.
- The earlier Docling adoption/layout mismatch and unsuccessful DocLoop/parser2 history are recorded as owner-reported context; do not infer parser2 root causes without further source/history evidence.

### Required readiness tracks

1. **Track A — Canonical contract readiness:** identity, ordered roots/hierarchy, typed content, provenance, source dispositions, schema/snapshot integrity, persistence/reload and consumer compatibility.
2. **Track B — Scan-to-emit readiness:** source mould, structural entry points, ownership, segmentation/detection/resolution/verification/emission, context-specific math/table/paragraph behavior, source reconciliation and real-PDF behavioral evidence.

Canonical snapshot integrity remains necessary but cannot alone establish readiness. Both tracks must be sufficiently defined and demonstrated for the capability profile before a production implementation increment is proposed.

### Entry criteria

EC-01 through EC-08 cover source fidelity, processing boundaries, common bounded specialization, mathematical fidelity, table fidelity, canonical representation, provenance/accountability and real-PDF regression qualification.

**EC-09 — Complete behavioral test evidence** is mandatory. Tests must prove observable behavior and invariants across the complete relevant workflow. For PDF-to-CanonicalDocument, representative actual PDFs must traverse the relevant production path and assertions must compare content, structure, layout, reading order, semantic relationships, cell/paragraph ownership and persistence/reload outcomes against independently established source expectations. Node counts/types, method calls, successful returns, seam tests, test quantity and coverage are not sufficient proof of whole-pipeline correctness.

Existing tests are not to be discarded wholesale. Classify them as unit/mechanics, component/contract, workflow/integration, end-to-end behavioral or regression evidence. Seam tests remain useful for isolation and diagnosis, but do not close end-to-end requirements. The root `AGENTS.md` §4.3 now makes this a mandatory behavior for all coding agents.

### Evidence and status

- Static source inspection confirms general math grouping excludes table-owned lines in `resolve.py`, while table-cell equation classification/grouping/reconstruction is implemented through separate helpers in `emit.py`.
- `_block_runs()` preserves mixed style runs and inline math-related metadata; `Paragraph` is an existing canonical type.
- `CanTableCell.content` is typed as `list[TextRun]`; this alone does not prove content loss. Trace actual emitted data through canonical validation, persistence and reload.
- Existing math reconstruction is substantial, but prior equation reviews record residual domain-specific and qualification concerns. Do not equate LaTeX emission with mathematical correctness.
- The new processing gap review records PG-01–PG-06 and source references: `docs/chatgpt/reviews/canonical-document-processing-gap-review-20261205.md`.
- Contract entry criteria: `docs/chatgpt/designs/canonical-document-contract-v1.md` §21.
- Revised system impact and two-track plan: `docs/chatgpt/implementation/canonical-document-v1-impact-analysis.md` §11.
- No tests were executed in this documentation review. No production code, tests, migrations, APIs or runtime behavior were changed or authorized.

**Disposition:** DESIGN / QUALIFICATION REQUIREMENTS RECORDED; IMPLEMENTATION NOT AUTHORIZED. Next work is a source-to-canonical fixture/evidence matrix, including trusted expected transcriptions, actual workflow assertions and historical regression reconciliation. Then present a bounded implementation plan for owner approval.

## 2026-12-05 — Use the existing PDF corpus for EC-08/EC-09 qualification

**Owner correction:** A substantial PDF corpus already exists under `tests/unit/fixtures/pdfs/`. The next step is not to find or create representative PDFs from scratch. Inventory and map the existing corpus and its tests first.

Static repository-tree inspection on the chores branch found 316 PDFs: 69 directly under the fixture directory and 247 source-page PDFs under `m6_source_pages_20261130/`. The associated generated equation corpus is referenced by `test_generated_equation_corpus.py`, whose assertions specify 1,601 records across 211 source IDs and a 247-page manifest. These are artifact/count facts, not proof that every PDF is exercised or correct.

Initial test inspection found relevant coverage across extraction, equation, prose/math, table topology, table equations, synthesized table E2E, canonical reload and pipeline workflow tests. Important distinctions emerged:
- `test_document_extraction.py` provides strong extraction/geometry/source-reference contract evidence.
- `test_fixture_equations.py` and `test_fixture_prose_math.py` exercise real fixtures through segment/detect/resolve/emit helpers, but need assessment for full runner-to-canonical behavior and semantic assertions.
- `test_a2_p16_table_row_integrity.py` and `test_table_x_equations.py` assert real-PDF table/cell behavior; trace their output through canonical persistence and reload.
- `test_equation_production_integration.py` includes public emit behavior and a native-PDF canonical JSON reload path, but some source content is synthesized.
- `test_document_pipeline_real_pdf.py` exercises an actual PDF upload/status path, but key orchestrator processing assertions use mocks.
- `test_generated_equation_corpus.py` verifies corpus/manifest integrity; it does not itself prove PDF-to-canonical behavior.

These are initial static classifications, not final verdicts. No tests were run. See processing gap review §9 for the inventory and next-step matrix.

**Revised next step:** enumerate existing PDFs and manifests; map each fixture to tests, source pages/regions, pipeline path, expected-result provenance and assertion level; identify unexercised fixtures and missing behavioral assertions; select a representative qualification subset from the existing corpus. Add or generate a fixture only when a concrete missing source case is demonstrated. Do not presume existing tests are inadequate, and do not rewrite them wholesale.

**Disposition:** EC-08/EC-09 qualification proceeds from the existing corpus. Implementation remains unauthorized.


## 2026-12-06 — SD-10 adversarial evidence review

**Scope:** PyMuPDF-native table candidate detection and source-supported boundary evidence for the seven selected PDF fixtures. Repository branch: `chore/canonical-document-docs-baseline`. PyMuPDF/MuPDF version in the committed observation and exploration artifacts: 1.28.2.

**Evidence:** `docs/chatgpt/ideas/solutions/sd-10-adversarial-evidence-review-20261206.md`; amended design: `docs/chatgpt/ideas/solutions/sd-10-table-detection-and-boundary-reconstruction.md` §§9–10. Source PDFs and observations: `docs/chatgpt/testdata/`; native exploration: `artifacts/pymupdf-table-exploration-v2/`.

### Source inventory recorded

- `a2_p09.pdf`: four genuine tables (M, N, O, P).
- `a2_p19.pdf`: three genuine tables (JJ, KK, LL).
- `t_quantities.pdf`: one genuine table (C).
- `t_periodic.pdf`: one structured periodic-table chart represented by two spatially separated grid components.
- `e_equations.pdf`, `bigler_p314.pdf`, and `chem_p12.pdf`: no semantic tables; their alternate/default candidates include false positives.

The default `find_tables()` attempt finds the four `a2_p09` tables, Table LL, and both periodic-chart grid components; misses Tables JJ and KK and Table C; and returns false-positive framed-panel candidates on `e_equations` and `bigler_p314`. The `text` strategy returns a page-wide candidate on all seven pages. Mixed strategies also produce false positives and over-merged candidates. See the review document for exact candidate/source bounds and strategy comparisons.

### Recommendation / finding entries

- **SD10-R01 — HIGH / OPEN:** Establish an independent source-table inventory before candidate precision/recall adjudication. Native candidates are not a completeness census; the default attempt misses three genuine conventional tables.
- **SD10-R02 — HIGH / DESIGN AMENDED; SOURCE ADJUDICATION OPEN:** Define `BOUNDARY_SUPPORTED` per edge, with recorded source coordinates and evidence type. Candidate bbox, cell count, extraction text, and regularity are not independent boundary support.
- **SD10-R03 — HIGH / DESIGN AMENDED:** Include image-placement rectangles in candidate-boundary coverage checks. Table O and Table C contain image placements within table regions; text/drawing-only comparison is incomplete.
- **SD10-R04 — MEDIUM / DESIGN RESOLVED; VISUAL CONFIRMATION OPEN:** Represent one logical table/chart as evidence-linked page-local region components, each independently bounded. Do not force components into a whitespace-spanning rectangle or split them into unrelated logical entities.
- **SD10-R05 — HIGH / DESIGN AMENDED:** Classify native attempts as baseline, alternate, derived, or parameter probe. Paths reuse, union, refinement, aliases, and explicit-default probes are not independent confirmations. Alternate strategies require a source-observation reason.
- **SD10-R06 — HIGH / OPEN:** Adjudicate the three default false negatives: Tables JJ and KK on `a2_p19`, and Table C on `t_quantities`. Preserve the partial JJ candidate and over-merged KK/LL candidate as such.
- **SD10-R07 — MEDIUM / DESIGN RESOLVED; VISUAL QUALIFICATION OPEN:** Orientation-aware solution is specified. The page is portrait with rotation 0, but chart-area text directions are approximately (0, -1), and the main grid is 18 page-axis bands by seven columns. Preserve page-space evidence and use a component-local frame to reconcile conventional seven-period/eighteen-group semantics and the detached series. The original PDF still requires visual review before correcting the source description or claiming fixture qualification.
- **SD10-R08 — MEDIUM / DESIGN AMENDED:** Keep table-region boundary adjudication separate from row/column/cell topology. Refinement changes topology substantially on Tables N and LL and the periodic chart without changing the native outer bboxes; PD-11 owns topology.
- **SD10-R09 — HIGH / OPEN:** Render the original PDFs for targeted visual adjudication of unresolved boundaries, particularly Table JJ's lower/right edge, Table KK's unruled outer edge, and the periodic chart's full grouping. The current review inspected structured observation bundles but did not render the original PDFs.
- **SD10-R10 — MEDIUM / DESIGN AMENDED:** Keep title/caption/axis-label association separate from the data-grid bbox (PD-16/PD-18). A candidate's inclusion or exclusion of a title does not by itself prove a grid-boundary defect.

### Disposition and qualification

The SD-10 design has been amended to incorporate the source-inventory, per-edge evidence, image-placement, discontiguous-region, attempt-provenance, caption/grid, and abstention requirements. The review is source-observation-level evidence, not visual closure: the seven original PDFs were not rendered during this review. No production pipeline source was inspected, no production code or tests were changed, and no tests were run.

**Disposition:** SD-10 SOLUTIONING COMPLETE for boundary evidence rules, component-local orientation, discontiguous region sets, image-placement coverage, attempt provenance, and abstention. Source-specific visual adjudication remains open for Table JJ, Table KK, and the periodic chart; source inventory/recall adjudication and production implementation qualification remain outstanding. Implementation is not authorized.


## 2026-12-06 — SD-10 boundary solution completed

The SD-10 solution design now closes the previously underspecified boundary rules:
- Each page-local component has independent edge support; the logical entity is not assigned a whitespace-spanning bbox.
- Rotated content uses an evidence-derived component-local frame (origin and orthogonal basis) mapped to immutable page coordinates. Page rotation is distinct from component orientation; all transformed rectangle corners are retained as polygons.
- Discontiguous components belong to one logical table/chart only when labels, sequence, visual conventions, or other source observations support that association.
- Boundary support is per component and per edge. Missing support, orientation ambiguity, or uncertain component association requires explicit abstention.
- Native baseline/alternate/derived attempts remain provenance-bearing algorithm outputs, never independent source observations.

Periodic-chart orientation is resolved at the design level from structured observations (portrait page, rotation 0, chart text direction approximately (0, -1), page-axis grid 18-by-7, detached 14-by-2 component). The chart-local frame reconciles this with the conventional seven-period/eighteen-group interpretation. This does not claim that the original page has been visually adjudicated.

The remaining SD-10 items are source-evidence qualification, not open design questions: independently adjudicate source inventory/recall; visually settle Table JJ and Table KK outer edges and the periodic chart grouping/transcription; then validate any separately authorized implementation. See the updated SD-10 design §§7, 9.10–9.13 and adversarial review §§7–9.

**Disposition:** SD-10 SOLUTIONING COMPLETE; SOURCE VISUAL QUALIFICATION PARTIAL/OPEN; IMPLEMENTATION NOT AUTHORIZED.


## 2026-12-06 — SD-10 / SD-11 combined capture-to-evidence solution completed

**Solution artifact:** `docs/chatgpt/ideas/solutions/SD-11-pymupdf-capture-api-and-flags.md` §12  
**Reconciled design:** `docs/chatgpt/ideas/solutions/sd-10-table-detection-and-boundary-reconstruction.md` §§9.10–9.13  
**Evidence review:** `docs/chatgpt/ideas/solutions/sd-10-adversarial-evidence-review-20261206.md`

The combined design now specifies one immutable PyMuPDF source capture and a traceable hand-off into SD-10 boundary adjudication and the existing specialist pipeline. It resolves the interface between:
- immutable page-space coordinates, page rotation, and evidence-derived component-local orientation frames;
- logical table/chart entities and one-or-more discontiguous page-local region components;
- per-component/per-edge support records referencing original drawing, text, and image-placement observations;
- native baseline/alternate/derived/parameter-probe attempt provenance and independent source inventory;
- explicit conflict/abstention, source-review dispositions, and ownership boundaries with PD-11/12/16/17/18/19/20–22;
- capture/archive/reload and complete scan-to-emit behavioral qualification.

The periodic-chart example is specified as one logical chart with two page-space components, interpreted through its local orientation and explicit labels/sequence. No whitespace-spanning source boundary is introduced. Candidate bboxes and detector agreement are not independent boundary evidence.

**Qualification remains separate from solutioning:** the seven-document SD-10 review did not render the original PDFs. Table JJ's lower/right boundary, Table KK's unruled outer boundary, and the periodic chart's full visual grouping/transcription remain open visual-adjudication items. Implementation, tests, dependency changes, OCR expansion, and runtime changes remain unauthorized. The combined design adds SD11-AC-10 through SD11-AC-16 to the existing SD11-AC-01 through SD11-AC-09 and preserves EC-09 end-to-end qualification.

**Disposition:** SD-10 / SD-11 SOLUTIONING COMPLETE; SOURCE VISUAL QUALIFICATION PARTIAL/OPEN; IMPLEMENTATION NOT AUTHORIZED.


## 2026-12-06 — PDF table capability taxonomy, matrix, and PyMuPDF 2.2 assessment

**Solution artifact:** `docs/chatgpt/ideas/solutions/SD-11-pymupdf-capture-api-and-flags.md` §§14–20.

The SD-11 solution now includes the broader architecture requested for table capability engineering:
- A construction taxonomy spanning ruled, partially ruled, borderless, fill-defined, hybrid, raster, mixed native/raster, glyph-outline, merged/irregular, rotated, discontiguous, multi-panel, cross-page, nested, matrix/chart, form/report, tagged and adversarial PDFs.
- Cross-cutting dimensions and explicit non-table lookalikes, avoiding a naïve full Cartesian fixture matrix.
- **The capability and limitation matrix as the central next deliverable**, mapping each construction family to the 1.28.2 observation baseline, PyMuPDF 2.2 capabilities, residual limitations and platform disposition.
- A stage-owned architecture from PDF construction and immutable observations through layout candidates, independent source inventory, SD-10 boundary/orientation adjudication, PD-11 topology, PD-12 content ownership, semantic interpretation, source reconciliation and CanonicalDocument emission.
- A version assessment of PyMuPDF 2.0, 2.1 and 2.2. PyMuPDF 2.2 is recommended as the qualification target because of integrated layout/structured outputs and table-specific correctness fixes. The 1.28.2 SD-10 observation corpus remains the comparison baseline.
- A controlled version-comparison and risk-based qualification plan using the existing real PDF corpus plus narrowly designed synthetic cases.

**Version decision:** Recommend qualifying PyMuPDF 2.2 before promoting it. No pyproject.toml or runtime dependency change was made; the open-ended `pymupdf>=1.28.0` declaration remains unchanged pending compatibility, performance and EC-09 behavioral evidence.

**Outstanding qualification:** CAP-01 through CAP-06 are recorded in SD-11 §19. The matrix is an engineering design baseline, not evidence that every construction family is implemented or qualified. Source-specific SD-10 visual adjudication remains open as previously recorded.

**Disposition:** CAPABILITY ARCHITECTURE / MATRIX DOCUMENTED; VERSION TARGET RECOMMENDED; QUALIFICATION OPEN; IMPLEMENTATION AND DEPENDENCY CHANGE NOT AUTHORIZED.

## 2026-12-06 — PyMuPDF 2.2 focused-run analysis reconciled into SD-10 / SD-11

**Evidence commit:** [`780ac0f7ff0b93fb245b00eb496bd09bd7ca2992`](https://github.com/balajit/learning_platform/commit/780ac0f7ff0b93fb245b00eb496bd09bd7ca2992) — seven artifacts under `artifacts/pymupdf-table-exploration-v4/`.
**Updated solutions:** `docs/chatgpt/ideas/solutions/sd-10-table-detection-and-boundary-reconstruction.md` §9.14; `docs/chatgpt/ideas/solutions/SD-11-pymupdf-capture-api-and-flags.md` §§15, 17, 19, 21.

The seven one-page artifacts were generated with PyMuPDF 2.2 / MuPDF 1.28.6, Python 3.13.15, macOS 27.2.1 arm64. Each includes six `find_tables()` attempts plus `Document.to_json()` and `Document.to_markdown(page_chunks=True)` output; OCR was disabled. All 42 table attempts and 14 layout serializer calls completed successfully.

**Empirical findings:**
- Layout-gated `find_tables()` returned five candidates across the seven pages; pure line detection returned nine; `union=True` returned nine. These are candidate counts, not recall/precision scores.
- Layout gating found Table C on `t_quantities` where pure lines found none, and avoided page-wide false-positive 1×2 candidates on Bigler/equations. Pure lines/union recovered additional A2 page 9 and detached periodic-chart candidates, but also produced those false positives.
- A2 page 19 produced a single page-spanning candidate over the JJ/KK/LL area in layout mode, while pure lines/union returned only LL. `to_json()` and `find_tables()` disagreed on table dimensions.
- The periodic chart produced an 18×7 main component in `find_tables()` and a detached 14×2 component only in pure-line/union modes; `to_json()` described the main region as 18×2. `refine=True` changed the grids to 19×14 and 20×4 and its extraction preview contained damaged element strings.
- A2 page 9 showed different segmentation among layout-gated, pure-line/union, `to_json()` and `to_markdown()` outputs. `to_json()` classified one region as picture and merged adjacent source tables into one layout table; the Markdown page boxes classified a different set of regions as tables.
- Bigler and equations confirmed that pure-line/union paths can produce large false-positive tables on prose/formula pages. `to_json()` and `to_markdown()` also disagreed on formula-versus-table classification.
- These results reinforce that layout analysis, `find_tables`, union, refine, and Markdown/JSON layout serializers are derived algorithmic projections. They are not independent source evidence and must not be treated as votes or semantic proof.

**Version-state correction:** The repository at the supplied artifact commit already declares `pymupdf>=2.2,<2.3` in `pyproject.toml` and locks PyMuPDF 2.2 in `uv.lock`. This supersedes the earlier SD-11 note that the dependency declaration remained at `>=1.28.0`. The original 1.28.2 SD-10 source-observation artifacts remain historical; no matching 1.28.2 table-exploration bundle was found at the prior v3 artifact path, so a same-script version delta is not yet established.

**Qualification inventory:**
- CAP-01 — NOT_STARTED: full repository PDF corpus taxonomy mapping remains outstanding.
- CAP-02 — IN_PROGRESS: seven-document source inventory and 2.2 candidate/layout comparison exist; full corpus mapping and visual source adjudication remain.
- CAP-03 — IN_PROGRESS: 2.2 run captured; same-script 1.28.2 comparison, targeted 2.2 fix verification and performance measurements remain.
- CAP-04 — IN_PROGRESS: seven focused 2.2 outputs analyzed; independent boundary, topology and content-ownership qualification remains.
- CAP-05 — NOT_STARTED: construction-to-specialist/CanonicalDocument mapping remains.
- CAP-06 — NOT_STARTED: EC-09 real-PDF scan-to-emit behavioral qualification remains.

**Disposition:** Initial PyMuPDF 2.2 focused-run evidence captured and analyzed; SD-10/SD-11 design updated. Qualification remains OPEN. No runtime pipeline implementation or dependency change was made in this documentation update. The exploration script was separately authorized and updated earlier.
**Follow-up editorial verification:** SD-10 commit [`e9dfa389fdf5d67ee464a00715b2453390379dd9`](https://github.com/balajit/learning_platform/commit/e9dfa389fdf5d67ee464a00715b2453390379dd9) corrected the procedure numbering and consolidated the 2.2 `use_layout` / `union` explanation. SD-11 commit [`42da388c3f1e86f229c0d03ce76bcc32eb28cb34`](https://github.com/balajit/learning_platform/commit/42da388c3f1e86f229c0d03ce76bcc32eb28cb34) kept the T03/T04 construction classification explicitly unconfirmed pending source geometry and added official links for JSON/Markdown layout contracts.

**Final document-order/wording checks:** SD-11 history is placed before §21 in commit [`1241c1243624b6bb8ff7a6e252dd813312290ad8`](https://github.com/balajit/learning_platform/commit/1241c1243624b6bb8ff7a6e252dd813312290ad8); SD-10's repeated union explanation was consolidated in commit [`8c89d5237ae8e70146b935fc591910d2fed0da97`](https://github.com/balajit/learning_platform/commit/8c89d5237ae8e70146b935fc591910d2fed0da97).

## 2026-12-06 — SD-18 page layout and spatial organization solution completed

**Evidence reviewed:** `pymupdf-image-exploration-v1` focused/full records committed in `56de1d8141e29d35353b303b5386eaca59440404`, seven independent source descriptions, PD-18, the current solution template, and SD-10–SD-17.

**Existing image/figure solution state:** SD-13–SD-17 were already present on the branch and their documented API findings align with the committed image-exploration records. They distinguish image occurrences/resources, preserve xref-zero and repeated placements, separate clip/group records from painted paths, and record the observed mask/colorspace conversion limitations. They were not recreated.

**New solution:** `docs/chatgpt/ideas/solutions/sd-18-page-layout-and-spatial-organization.md`.

The design establishes:
- immutable page-frame and coordinate interpretation, including separate MediaBox/CropBox, page rotation, and derived transforms;
- page-local region inventories that consume SD-10–SD-17 ownership evidence rather than duplicating table/figure detection;
- component-preserving, nested, overlapping, and discontiguous regions;
- spatial relationships distinct from semantic attachment and text reading order;
- bounded region-local re-examination with explicit abstention;
- lifecycle participation, source-grounded examples, validation requirements, and explicit scope deferrals.

**Evidence boundary:** All seven image-exploration pages report page rotation zero; non-zero rotation and CropBox-offset behavior remain unqualified. Visual source adjudication remains required for material region boundaries. Validation in SD-18 is designed, not executed.

**Disposition:** SD-18 solution design complete; visual and coordinate-edge qualification remains open. No production implementation or runtime behavior was changed.


## 2026-12-06 — Graph-associated data and duplicate table emission boundary

**Review finding:** The existing SD-13–SD-18 designs preserve chart/figure components and table cell content, but did not explicitly distinguish a graph-internal data grid from a separate table that happens to be near or related to a graph. Without this distinction, the same data could be emitted twice, or a genuinely independent table could be suppressed.

**Design updates:**
- SD-15 §3.9 now defines graph-data association for (1) visibly integrated chart data grids, (2) separate source tables associated with a graph, and (3) underlying non-visible embedded chart data objects.
- Graph data remains structured and traceable to source observations/cells, while a supported graph-internal grid is represented as a graph component and is not emitted a second time as an independent table.
- Separate tables remain independently representable even when values overlap with a graph.
- SD-12 retains ownership of source-backed cell content and explicitly defers the graph association and output-projection decision to SD-15/document output. No source observations or cell content are deleted.
- Explicit unresolved, conflicting, partial, and unavailable outcomes prevent unsupported suppression or fabricated datasets.

**Evidence limitation:** The seven existing fixtures do not include a qualified graph with an integrated data grid or a PDF with confirmed recoverable embedded chart-workbook data. This is a solution-design contract requiring dedicated source cases and visual/source-object validation. PyMuPDF observations of plotted paths and labels must not be mistaken for access to the original workbook dataset.

**Disposition:** Graph-associated data handling is now explicitly designed across SD-15 and SD-12. Source-case qualification remains open; no runtime implementation was changed.


## 2026-12-06 — SD-20 structural ambiguity and confidence solution completed

**Solution artifact:** `docs/chatgpt/ideas/solutions/sd-20-structural-ambiguity-and-confidence.md`.

**Investigation:** Reviewed PD-20 and its boundaries with PD-00–PD-19, PD-21, PD-22, and the existing SD-10–SD-18 solution architecture. Researched PDF Association guidance on PDF/Tagged PDF and logical structure, W3C reading-order guidance, recent 2026 work on conformal prediction and hallucination-aware selective OCR, and the OmniDocBench document-parsing benchmark.

**Design decisions:**
- Uncertainty is claim-level and scoped to the smallest affected observation, relation, component, region, page, or cross-page relationship; it propagates only through dependent claims.
- Direct source observations, visual adjudication, structural source facts, derived API projections, inferred relationships, external references, and review decisions have distinct evidence roles.
- Correlated API/model outputs are not independent votes. Evidence derivation and dependency must be recorded before combining signals.
- Alternatives, conflicting evidence, partial support, missing modalities, and non-exhaustive candidate spaces are first-class states; a forced single winner is prohibited when the evidence does not establish one.
- Qualitative evidence levels are not probability bands. Numeric confidence is permitted only for an explicit claim type and a representative, source-disjoint calibration/evaluation population.
- Candidate ranking, probability of correctness, acceptance thresholds, completeness, and operational disposition remain distinct.
- The design defines local uncertainty propagation, partial-structure composition, review packets, risk-aware abstention, and validation metrics for accepted correctness, selective risk/coverage, critical errors, omissions, alternative recall, calibration, and provenance.
- Conformal prediction and learned confidence models remain optional future techniques, not current requirements.
- The claim-assessment dispositions are explicitly mapped to Canonical Document Contract v1 §9; existing source disposition and provenance contracts are reused rather than introducing a parallel canonical uncertainty/status model.

**Evidence limitation:** The current seven-page PyMuPDF 2.2 evidence set demonstrates conflicting derived projections and the need to preserve alternatives, but it does not provide adjudicated claim-level labels or a representative calibration corpus. No numeric confidence, thresholds, calibration quality, or measured abstention performance is claimed. The validation plan is designed, not executed.

**Disposition:** SD-20 solution design complete; empirical calibration and source-case qualification remain open. No production implementation or runtime behavior was changed.
