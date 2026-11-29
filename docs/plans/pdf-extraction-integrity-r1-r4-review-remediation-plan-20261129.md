# PDF Extraction Integrity — R1–R4 Review Remediation Plan

**Date:** 2026-11-29  
**Review target:** ec07eed024fe4a5c10dc3a68da85d32fee5d994a  
**Reviewed commits:** 6492c48, 388c0f1, 9959db6, a822bd3, ec07eed  
**Branch:** feat/pdf-extraction-integrity-reconstruction  
**Review source:** ChatGPT adversarial review of the R1–R4 implementation and committed evidence.

## 1. Purpose and disposition

This plan tracks the six specific findings raised by the review of the R1–R4 closure commit. The implementation at ec07eed contains substantial work and should be preserved. The review nevertheless found three correctness defects, two qualification gaps, and one documentation-status inconsistency.

**Disposition: R1–R4 closure is not accepted pending this bounded remediation.** This plan supersedes the R1–R4 VERIFIED closure claim at ec07eed only to the extent of the six findings below. It does not reopen the accepted R0 baseline interpretation, replace the original residual-gap plan, or authorize R5 work.

The original implementation plan remains the source for the broader R0–R5 architecture, contracts, and sequencing. This document is the focused execution plan for review items RV-01 through RV-06.

## 2. Scope and boundaries

### In scope

- Correct document-level completeness/certification accounting.
- Preserve original source page identity when capturing explicit page subsets/parts.
- Prevent geometric coverage alone from proving semantic native-only completeness.
- Prove the actual OCR worker output traverses archive binding, serialization, reload, and completeness.
- Complete invocation-budget qualification across supported table-discovery entry points and strategies.
- Reconcile stale R3/R4 package status text in the original implementation plan.
- Update the existing engineering recommendations ledger and ChatGPT decision ledger with implementation status and evidence.

### Explicitly out of scope

- R5 serial/xdist population-equivalence, full-suite qualification, cross-platform lockfile qualification, or final project-wide closure.
- Reopening the owner-approved R0 comparison (39/38 baseline failures versus 21 current failures).
- Changes to max_math_depth, server-test prerequisites, or unrelated extraction limits.
- Pipeline rewrites, detector replacement, broad schema redesign, migrations, legacy compatibility branches, fixture masking, or weakening existing assertions.
- Synthesizing mixed native/OCR subregion outcomes without a separately authorized provider contract.

## 3. Findings and atomic acceptance criteria

### RV-01 — Document-level failures must participate in completeness and certification

**Severity:** P1 · **Package:** R2 · **Status:** VERIFIED

**Observed defect:** verify_completeness() reconciles page-level failures/coverage and archive/layout evidence but does not reconcile document-level DocumentExtraction.coverage or top-level document failures. A document capture failure can therefore be absent from the certification derivation even when failed document facets are persisted.

**Required work**

1. Inventory the document-level coverage/failure fields and all callers of verify_completeness().
2. Define deterministic accounting for document facets with observed, absent, unsupported, failed, and unavailable dispositions. Preserve the distinction between an optional absent facet and a failed/unavailable required facet; do not mark every empty facet as failure.
3. Reconcile top-level DocumentExtraction.failures (or the actual canonical field name at the implementation revision) into findings and accounting without double-counting page failures.
4. Ensure the derived extraction and certification statuses cannot be certified when a required document facet failed or mandatory document capture is unavailable.
5. Preserve separate extraction, projection, and certification statuses; do not collapse them into one status.
6. Add mutation and integration tests for document capture failure with otherwise complete page evidence and a successful independent native census.
7. Exercise the actual attach/binding path and assert the persisted ExtractionBinding remains non-certified, with the failed facet and reason discoverable after archive reload.
8. Add controls proving legitimate optional-absent facets do not automatically become failures.

**Acceptance:** a failed/unavailable mandatory document facet cannot be omitted from the completeness report or produce a certified binding; optional absence retains its declared semantics; findings and accounting are deterministic and non-duplicative.

**Evidence:** exact test node IDs, raw output, serialized report/binding, archive reload result, and mutation-test result.

**Execution result (2026-11-29):** `verify_completeness()` now accounts for top-level document failures and document coverage without duplicating page coverage. Failed document facets prevent certification while optional `absent` facets retain non-failure semantics. Binding/archive reload and successful-census integration tests preserve the failed facet and reason. Focused RV execution passes; raw output is recorded in `verification/fixtures/phase4/rv_20261129/rv_focused.txt`.

### RV-02 — Preserve original page identity across explicit page subsets

**Severity:** P1 · **Package:** R2 · **Status:** VERIFIED

**Observed defect:** capture_document() derives page numbers from subset-local enumeration. A later partition can be renumbered from page 1, creating duplicate or incorrect source references.

**Required work**

1. Trace the page identity contract through the PyMuPDF page object, capture API, PageExtraction, SourceReference, archive manifest, runner partitioning, and aggregation.
2. Carry the original one-based source page number through explicit subset capture. Do not infer global identity from the subset's local index.
3. Preserve compatibility for the full-document capture path and any existing callers that pass page sequences.
4. Add a multi-part test with a document split into at least three parts; capture a later part independently and assert original page numbers survive in every page-level source reference and archive record.
5. Aggregate the parts and prove no page identity collision, overwrite, gap, or duplication occurs; assert expected-page and completeness accounting covers the original document.
6. Add negative tests for missing, duplicate, or invalid source page identity. Fail explicitly rather than silently assigning a plausible local number.

**Acceptance:** page identity is invariant under partitioning; part-local position is never substituted for original source position; full-document behavior remains unchanged; aggregation accounts for every original page exactly once.

**Evidence:** exact focused tests, page/source-reference inventories per part, aggregated archive manifest, and completeness report.

**Execution result (2026-11-29):** Explicit page subsets now use each page object's original zero-based `number` plus one, reject missing/invalid/duplicate identity, and retain original source references through three independently captured parts, aggregation, archive write, and reload. Full-document capture remains covered by the existing inventory tests.

### RV-03 — Geometry must not be treated as semantic native-content completeness

**Severity:** P1 · **Package:** R4 · **Status:** VERIFIED

**Observed defect:** the current full rectangle-union coverage condition is more conservative than the former 0.95 threshold, but still treats geometric coverage as sufficient to select native_only. Bounding-box coverage does not prove that the extracted text actually accounts for the image's relevant content.

**Required work**

1. Trace the current _ocr_textless_pages() decision inputs and all downstream consumers of native_only.
2. Define the minimum evidence required to establish native-only reconciliation. The definition must include content sufficiency, not just bounding-box union area. Do not invent an unapproved heuristic; if semantic completeness cannot be established from available evidence, retain unresolved and preserve OCR-required evidence as appropriate to the existing contract.
3. Keep union-area and geometry metrics as diagnostics only. Do not let floating-point tolerance silently convert a non-zero uncovered region into semantic proof.
4. Add adversarial tests where rectangles geometrically cover the entire image but extracted text is empty, trivially small, unrelated, or otherwise insufficient under the declared contract.
5. Retain boundary coverage for zero, partial, exact, overlapping, invalid, non-finite, reversed, zero-area, and out-of-region geometry.
6. Verify unresolved outcomes survive page evidence, archive serialization/reload, completeness, and persisted canonical binding; they must not be promoted to certified/native-only.
7. If the current model cannot represent the distinction, propose the smallest additive typed outcome needed and document the contract impact before implementing it. Do not introduce a broad schema redesign.

**Acceptance:** geometry is diagnostic, not semantic proof; no case with insufficient native content becomes native_only; uncertain cases remain explicitly unresolved and survive all persistence/completeness seams.

**Evidence:** decision-table tests, adversarial fixtures, serialized outcomes, archive reload, completeness report, and binding status.

**Execution result (2026-11-29):** Geometric union is now retained only as `native_coverage_area`/`native_coverage_ratio` diagnostics. Native-covered image regions remain explicitly unresolved because no authorized semantic content-completeness contract exists; complete, partial, empty, trivial, unrelated, invalid, and non-finite vectors remain fail-closed through archive/completeness tests.

### RV-04 — Qualify the complete OCR worker-to-archive production path

**Severity:** P2 · **Package:** R1 · **Status:** VERIFIED

**Observed gap:** worker persistence and archive round-trip are tested separately. The committed evidence does not prove that the worker's actual persisted payload is what the archive-binding path serializes and reloads.

**Required work**

1. Identify the production runner/worker result contract and the exact persisted page payload consumed by archive binding.
2. Build one integration test that executes the real _process_unit_pages() worker seam with a deterministic injected OCR provider/result.
3. Feed the worker-produced persisted output—not a manually reconstructed equivalent—through the actual _archive_binding() path.
4. Write and reload the extraction archive using the production serialization APIs.
5. Assert OCR region identity, status/reconciliation, provider identity, confidence, confidence threshold/policy, low-confidence count, source-image reference, and relevant diagnostics survive unchanged.
6. Run verify_completeness() on the reloaded evidence and assert failed/unresolved outcomes remain visible and cannot be certified (subject to the corrected RV-01 contract).
7. Include a negative/provider-failure or low-confidence vector so the test proves non-success outcomes are not dropped.

**Acceptance:** one executable end-to-end test covers worker → persisted payload → archive binding → archive write/reload → completeness, using the actual worker output at every transition.

**Evidence:** exact node ID, raw test output, worker payload, archive manifest/payload, reloaded typed outcome, and completeness/binding assertion.

**Execution result (2026-11-29):** The real `_process_unit_pages()` worker payload is passed directly into `_archive_binding()`, written and reloaded through production archive APIs, and reconciled with `verify_completeness()`. Low-confidence provider identity/threshold/policy/count/source image and provider-failure non-certification survive unchanged.

### RV-05 — Complete table-discovery invocation-budget qualification

**Severity:** P2 · **Package:** R3 · **Status:** VERIFIED

**Observed gap:** existing tests establish selected direct strategy and real-PDF paths, but do not demonstrate the per-strategy invocation budget for every supported public path named by the original plan.

**Required work**

1. Re-inventory actual supported entry points: normal _process_unit_pages(), extract_page_layout(), repair iterations, capture_page(), inspect_table_regions(), and public table helpers. Distinguish public production paths from internal helpers and document any path that intentionally delegates to another owner.
2. Define expected invocation budgets independently for strict-line, text-strategy, and alignment discovery, and separately count inspect_table_regions() invocations.
3. Instrument provider calls at the actual Page.find_tables() boundary; count successful and failed calls. Failed calls must not be misreported as accepted observations.
4. Exercise each supported public path, including cache hits, cache misses, repair iterations, supplied observations, and provider failure.
5. Assert that a supplied observation is reused rather than rediscovered, and that cache identity does not conflate source/page/geometry/configuration/strategy.
6. Persist machine-readable per-path/per-strategy counters and expected budgets, with exact test node IDs and raw output references.
7. If any named path is not independently supported or does not own discovery, document the call graph and justify the exclusion with a test at the owning boundary. Do not omit it silently.

**Acceptance:** every supported public path has an explicit, tested per-strategy budget; failed calls are counted; reuse is proven; counters and budgets are machine-readable and reproducible.

**Evidence:** invocation manifest, path-to-owner inventory, test node IDs, raw output/hash, and provider-call traces.

**Execution result (2026-11-29):** Direct inspection, `find_table_regions()`, `capture_page()` with and without supplied observations, `extract_page_layout()` including bounded repair, and normal `_process_unit_pages()` now have executable reuse/budget assertions. Provider failures remain error observations, and the raw focused/package/fast outputs plus machine-readable manifest are recorded under `verification/fixtures/phase4/rv_20261129/`.

### RV-06 — Reconcile stale R3/R4 statuses in the original implementation plan

**Severity:** P2 · **Package:** Documentation · **Status:** VERIFIED

**Observed defect:** the original plan's R3/R4 headings retain PARTIAL/IN PROGRESS text while later criteria and closure inventory say VERIFIED.

**Required work**

1. Update the original plan's R3/R4 package headings and any stale sequencing/test-matrix labels that still say OCR is deferred or tests are deferred after the package execution.
2. Preserve historical progress notes and prior decisions; do not rewrite execution history.
3. Add a dated review disposition pointing to this remediation plan and state that the ec07eed closure claim is superseded for the six findings until their gates pass.
4. Keep R5 explicitly separate and preserve the owner-authorized R0 decision verbatim in meaning.
5. Reconcile the engineering recommendations ledger and ChatGPT decision ledger with each item's actual status and evidence.

**Acceptance:** the original plan has one unambiguous current status for R1–R4, historical chronology remains intact, and the review/remediation relationship is explicit.

**Evidence:** diff of the original plan, ledger entries, and cross-links to this plan.

**Execution result (2026-11-29):** Original R3/R4 headings and deferred test labels now have one current verified status while historical execution notes remain intact. The original plan links this remediation plan and records that the ec07eed claim was superseded pending these gates. The engineering recommendations ledger and ChatGPT decision ledger now record RV-01 through RV-06 evidence, with R5 and the accepted R0 interpretation preserved separately.

## 4. Dependencies and execution order

Execute according to dependencies, not numeric package labels:

1. RV-01 and RV-02 (R2 correctness) — establish document-level certification accounting and global page identity first.
2. RV-03 (R4 correctness) — use the corrected completeness contract and preserve unresolved semantic coverage.
3. RV-04 (R1 integration qualification) — exercise the real worker/archive/completeness path against the corrected R2/R4 contracts.
4. RV-05 (R3 qualification) — complete invocation-budget evidence across all supported paths; implementation changes only where a measured duplicate/ownership defect is demonstrated.
5. RV-06 (documentation reconciliation) — update the original plan and both ledgers from verified implementation/evidence results. A preliminary status of OPEN/NOT_STARTED may be recorded immediately; final status changes must follow evidence.

Independent work may proceed in parallel only when it does not bypass these contract dependencies. Do not mark a parent item verified while any atomic criterion remains incomplete.

## 5. Required verification discipline

- Read current AGENTS.md, the original residual-gap plan, this remediation plan, the engineering recommendations ledger, and the ChatGPT decision ledger before changing code.
- Confirm branch and HEAD; preserve unrelated working-tree changes and do not reset, rebase, or overwrite user work.
- Establish exact pre-change focused node inventories and execute the relevant tests before implementation changes where feasible. Distinguish collected from executed tests.
- For each finding, run focused tests, then relevant package regression, then the configured fast non-server tier. Record exact command, revision, selected node IDs/count, pass/fail/skip/deselected counts, warnings, duration, exit code, and raw-output hash.
- Classify every failure against the applicable pre-change node outcomes and owner-approved baseline. Do not weaken assertions or update expected outputs merely to obtain green tests.
- Preserve native evidence, OCR evidence, canonical projection, archive identity, and certification as distinct layers.
- Verify serialized artifacts after reload, not only in-memory models.
- Update each atomic criterion with status and evidence as soon as it is completed. Reconcile the inventory after every interrupted or failed operation.
- No R5 serial/xdist population comparison, cross-platform lockfile qualification, server-tier execution, or unrelated full-suite expansion is part of this remediation.

## 6. Commit and scope control

The owner requested implementation of the six review items through this plan. That authorization is limited to the criteria above. Follow AGENTS.md: keep implementation/test changes in the working tree and do not commit or push them until the owner explicitly approves the specific commit. Documentation updates required by RV-06 are in scope, but do not create duplicate plans or reports beyond this plan and the evidence artifacts required above.

## 7. Closure gate and reporting

R1–R4 review remediation is complete only when:

- RV-01 through RV-05 are VERIFIED with the specified executable evidence;
- RV-06 is VERIFIED and the original plan/ledgers are internally consistent;
- all required focused and package regression tests actually executed;
- no new unclassified failure or lost page/OCR/table evidence remains;
- the final evidence references are reproducible from the recorded revision.

R5 remains OUT OF SCOPE for this remediation and must not be implied complete.

Final report must include each RV item, atomic criterion counts/statuses, files changed, exact commands/results, evidence paths/hashes, unresolved limitations, and one overall disposition: COMPLETE, PARTIAL, or BLOCKED. Do not claim R1–R4 closure if any required criterion is only IMPLEMENTED, BLOCKED, or unverified.

## 8. Current review baseline

At plan creation, all six findings are OPEN. The review was performed against the repository tree at ec07eed024fe4a5c10dc3a68da85d32fee5d994a. This plan records review conclusions, not independent execution of the tests or remediation. The previously reported package test counts remain repository-reported evidence until reproduced by the remediation executor.

## 9. Current execution result

The remediation executor began at `b04ef50b1aa191c0322da6bf7fbc3e9d5e27039d` with a clean working tree. All six items are now `VERIFIED` within this plan’s scope: RV-01 (8/8 atomic criteria), RV-02 (6/6), RV-03 (7/7), RV-04 (7/7), RV-05 (7/7), and RV-06 (5/5).

The pre-change focused baseline passed 267 tests with one skip. The remediation-focused selection passed 40 tests with one skip, the relevant package regression passed 282 tests with one skip, and the fast non-server tier collected 1,790 tests and executed 1,711 tests: 1,683 passes, 16 approved residual failures, and 12 skips, with 79 deselected. The 16 fast-tier failures remain within the owner-approved R0 failure set; no new failure node was observed.

Raw outputs, SHA-256 hashes, invocation budgets, path ownership, criteria counts, and limitations are recorded in `verification/fixtures/phase4/rv_20261129/rv_result_manifest.json`. R5 remains explicitly out of scope, and no commit or push was performed for this remediation.
