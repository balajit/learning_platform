# PDF Extraction Integrity — Residual Gaps Implementation Plan

**Date:** 2026-11-29  
**Design reviewed:** `docs/chatgpt/designs/pdf-extraction-integrity-residual-gaps-29112026.md`  
**Reviewed implementation:** `89b1c2b`
**Plan origin:** `4900019` (initial plan commit); owner amendments recorded in `9348a63`.
**Code-under-test revision for R0:** `10fe38cbd4f3cbfa8ba7c3c03623332b467b2a5f` (the R0 commit adds evidence/documentation only)
**R0 evidence commit:** `4da68384825aa263588dbae27736dfb80d1ce124`
**Approved current-state baseline:** `verification/fixtures/phase4/r0_20261129/main_baseline_20261129.md` (owner-authorized 39-node `origin/main` result)
**Preserved historical baseline:** `verification/fixtures/phase4/full_suite_p2_20261129_classification.md` and `verification/fixtures/phase4/full_suite_after.txt`

## 1. Purpose and decision

This plan converts the residual-gap design into narrow, evidence-driven work packages. The design is directionally correct, but it was written against an earlier revision and is not an exact description of the current tree. The implementation already addresses the typed OCR fields, nested OCR persistence, OCR pre-provider refusal, census propagation into the binding, document-level capture invocation, and shared table-candidate normalization. Those areas still need focused qualification where the design identifies a missing production-path proof.

The remaining implementation work is concentrated in four areas:

1. explicit status and facet semantics for incomplete certification and document-capture failure;
2. actual resource-enforcement boundaries and their documentation;
3. production-path table evidence continuity and discovery invocation budgets;
4. conservative partial native/OCR coverage and machine-checkable qualification evidence.

No pipeline rewrite, detector replacement, assertion weakening, or fixture masking is authorized by this plan.

Implementation authorization is staged: **R0 is authorized for baseline and contract inventory; R1–R4 require an R0 gate result before code changes; R5 is reserved for final qualification after the work-package gates pass.**

## 1.1 Test-tier contract

The checked-in default pytest expression excludes both `slow` and `server` tests. Therefore `.venv/bin/pytest -q` is the **fast non-server tier**, not the full suite. Every report must name the tier and record its collection population.

| Tier | Selection | Purpose |
|---|---|---|
| Fast non-server | default `pytest -q` / `-m "not slow and not server"` | rapid serial and xdist feedback; excludes intentionally slow and service-dependent tests |
| All non-server | explicit `pytest -m "not server"` | serial/xdist qualification of every non-server test, including slow tests |
| Server | explicit `pytest -m server` | service-dependent tests only, with required PostgreSQL/service prerequisites |

The all-non-server tier includes slow tests and is an **explicit, on-demand qualification tier**; it is not part of default or routine fast feedback. The server tier is also explicitly invoked when its dependencies are available. This preserves the owner-approved policy that slow tests remain excluded from default runs and are run on demand. The serial and xdist comparison must use the same explicitly named tier, marker expression, collection set, pytest configuration, and dependency lock. A focused command must prove that its target node IDs executed; successful completion with the target deselected is not qualification evidence.

## 1.2 OCR sequencing decision (historical)

OCR is deliberately **demoted and deferred until the core native-PDF logic is complete**. This is a sequencing decision, not a removal of OCR support or a waiver of its safety requirements. The current strict OCR schema, pre-provider refusal, nested persistence, and unresolved partial-coverage behavior remain protected and must not regress. No new OCR implementation or OCR qualification work is authorized during the core-PDF phase.

The core-PDF phase consists of R0 baseline/contract inventory, R2 completeness and document-facet semantics, R3 table evidence ownership/lineage/reuse, and inventory/classification of non-OCR resource limits. R0 must assign each non-OCR limit to an existing core package only where directly relevant, or record it as a separately authorized follow-up; it must not be left implicitly inside deferred OCR work. Once the core gates are evidenced, OCR becomes the next priority: complete R1, complete the OCR-specific R4 policy, and then run R5 qualification. F-01, the OCR-specific portion of F-04, and F-08 remain explicitly open until that priority phase.

## 2. Verified disposition against the current tree

| Finding | Current verification | Plan disposition |
|---|---|---|
| F-01 OCR schema | `OcrRegionOutcome` now declares `confidence_threshold`, `confidence_policy`, and `low_confidence_count`; `_process_unit_pages()` validates outcomes. The remaining gap is a real low-confidence provider-through-runner round trip. | **Qualification gap** — add production-seam test. |
| F-02 OCR persistence | Runner copies validated OCR outcomes into nested `PageExtraction.evidence.ocr_regions`; archive binding preserves them. | **Closed in current scope** — retain regression coverage. |
| F-03 completeness/census | `verify_completeness()` records unavailable census as a failed finding, and attach copies the report extraction status into the binding. The report currently maps any failure to `partial`, and there is no distinct certification status. | **Partial** — add explicit certification semantics and identity-transition mutation tests. |
| F-04 resource admission | `max_ocr_regions` is checked before provider construction/rendering in `_ocr_textless_pages()`. Page/table/math limits still mix pre-work refusal with post-materialization detection. | **Partial** — classify every limit and add boundary tests; preserve current OCR refusal. |
| F-05 document capture | `_archive_binding()` invokes `capture_document()` and has a page-only fallback, but the fallback records only page coverage and does not enumerate failed document facets. | **Partial** — add explicit document-facet failure coverage. |
| F-06 table evidence | Candidate observations normalize into immutable evidence and topology attachment retains candidate identity/evidence. The production capture-to-emission continuity is not proven by a real fixture. | **Qualification gap** — add exact lineage and ambiguity tests. |
| F-07 table reuse | Normal runner capture caches regions for segmentation and detection; `extract_page_layout()` performs an inspection before `capture_page()`, which can inspect again. Invocation counts are not asserted across public paths. | **Open qualification/optimization gap** — define owner, remove duplicate discovery where safe, instrument supported paths. |
| F-08 partial native coverage | Coverage below `0.95` is unresolved, but `0.95` through less than `1.0` is still classified `native_only`. | **Open correctness gap** — remove area-threshold promotion to native-only unless complete relevant-content coverage is proven. |

## 3. Invariants and non-goals

### Required invariants

- Strict Pydantic validation remains enabled; provider output is never accepted through an untyped escape hatch.
- A refused OCR region causes no renderer or OCR-provider invocation for that region.
- A mandatory census failure cannot produce a certified-complete extraction result.
- Every expected document-level facet has an explicit observed, absent, unsupported, failed, or unavailable disposition.
- Candidate identity, bbox, boundary evidence, source methods, source references, and dispositions remain stable through canonical emission.
- Table discovery is page-scoped and strategy-aware; caching must not conflate distinct provider strategies.
- Partial native coverage is never silently promoted to native-only.
- The owner-authorized current-state baseline is immutable for this R0 qualification and is compared by exact node ID; the preserved 38-node artifact remains historical evidence.

### Non-goals

- No Docling normalization work; it remains deferred.
- No nested or cross-page table support; those remain explicit unsupported outcomes.
- No heuristic OCR promotion for uncovered subregions without a separately qualified provider contract.
- No widening of mutable graph/database fixtures for parallel execution.
- No changes to the approved failure assertions or coverage thresholds except where this plan explicitly replaces the unsafe F-08 policy.

## 4. Work packages

### R0 — Baseline and contract inventory

**Objective:** establish a reproducible starting point before code changes.

**Actions:**

- Record the current revision, working-tree scope, Python/dependency lock state, and pytest configuration.
- Record the three test-tier commands above, their marker expressions, and `--collect-only` node inventories. The default fast tier must not be called the full suite.
- Generate machine-readable current failure node sets for the fast and all-non-server tiers and compare each with the owner-authorized 39-node `origin/main` baseline. Preserve the historical 38-node population separately; do not treat 21-failure serial and 16-failure xdist reports as interchangeable.
- Record the exact target node IDs and selected counts for every focused OCR/table/status command.
- Inventory all callers of `verify_completeness()`, `_archive_binding()`, `capture_page()`, `capture_document()`, `inspect_table_regions()`, `detect_page()`, and `extract_page_layout()`.
- Inventory every configured extraction limit and classify its actual enforcement boundary (pre-allocation admission, pre-provider admission, bounded iteration, or post-materialization detection), scope, persisted failure outcome, and OCR/non-OCR ownership. Assign non-OCR follow-up work explicitly before the R0 gate closes: page/document and post-capture census limits to R2; table discovery/reconstruction limits to R3; OCR admission to deferred R1; `max_math_depth` to a separate math-reconstruction follow-up outside R1–R4 (retain its existing bounded behavior and do not silently expand this plan).
- Review `pyproject.toml` marker defaults and `uv.lock`; identify intended xdist/execnet changes versus unrelated resolver marker churn.
- Define the status vocabulary and ownership matrix before changing models.

**Evidence:** dated baseline manifest containing tier, marker expression, command, revision, exact collected/failed node IDs, approved-set intersection, out-of-set failures, warnings, dependency versions, lockfile hash, reproduction status, and the resource-limit inventory with enforcement-boundary classification. Include separate serial and xdist manifests for each tier actually qualified.

**Gate:** R0 passes for the owner-authorized fast and all-non-server non-server baselines when their exact comparisons are reproducible. The server tier remains collection-only because service prerequisites were not qualified, and OCR focused execution remains deferred by the approved sequencing decision. Regardless, no R1–R4 implementation package begins without a separate owner authorization after R0; R0 may produce only inventory/evidence changes.

**R0 result (2026-11-29; evidence commits `4da6838` and follow-up evidence on the current branch):** The authorized fast non-server run was executed against code revision `10fe38c` and produced 16 failures, 1,656 passes, 12 skips, and 79 deselections. All 16 current failure node IDs are members of the owner-authorized 39-node `origin/main` failure set; there are zero current-only failure nodes and 23 baseline-only failure nodes. This is a failure-set containment comparison, **not identical collection-population equivalence**: current fast collection has 1,684 nodes versus 1,628 on `origin/main`, with 1,548 common nodes, 136 current-only nodes, and 80 baseline-only nodes. The recovered all-non-server execution selected 1,751 nodes and produced 21 failures, 1,715 passes, 15 skips, 12 deselections, 14 warnings, and 219.82 seconds duration; all 21 failure node IDs are members of the owner-authorized 39-node baseline failure set. **This is failure-set containment, not an equivalent all-non-server baseline comparison:** the approved baseline run selected 1,628 fast-tier nodes, not the 1,751-node all-non-server population. It supports the statement that each observed failure node was already in the approved failure set, but does not establish population equivalence or a comprehensive no-regression result for the all-non-server tier. Three OCR targets were collected, not executed, under the explicit OCR deferral; 69 existing non-OCR completeness/verification/table focused nodes were collected and persisted. The server tier was collection-only because service prerequisites were not qualified. R0 did not produce a new serial/xdist equivalence run; that remains a later qualification requirement. GitHub combined status and workflow-run queries returned no records for the R0 evidence commit. The fast and all-non-server R0 gates pass; server execution and deferred OCR qualification remain outside the completed R0 scope. R1–R4 remain unauthorized pending separate owner approval.


### R0 review and package entry prerequisites (review of commit `88730cc`)

R0 is complete for its authorized inventory, collection, execution, and evidence requirements. The following are **entry conditions for the relevant later work packages**, not a reopening of R0 and not authorization to implement R1–R4.

**Baseline-comparison limitation**

The 39-node approved baseline was executed against the 1,628-node fast-tier population. The current all-non-server run selected 1,751 nodes. The 21 current failure IDs are all present in the approved 39-node failure set, but this is not a same-population all-non-server comparison. Package-level regression claims must therefore use exact pre-change and post-change node populations. R5 must either produce an all-non-server baseline on the approved baseline revision or explicitly retain this limitation; do not describe the current comparison as proof of zero regressions across the full 1,751-node population.

**R1 entry conditions — OCR priority phase**

- R1 remains blocked until the R2 and R3 core-PDF gates pass, as already required by the sequencing decision.
- The three OCR target IDs in `ocr_target_nodes.txt` were collected but not executed. When OCR work is authorized to begin, execute those exact targets against the pre-change tree first and retain their actual outcomes; collection alone is not a passing baseline.
- The all-non-server raw output contains incidental OCR runtime activity, including RapidOCR provider initialization and PyMuPDF `Pixmap.tobytes("png")` failures with `FzErrorArgument: Invalid bandwriter header dimensions/setup` in the `test_script_fragment_join` captured output. Focused OCR qualification remains deferred, but R1 must investigate and account for this observed runtime failure rather than assume OCR was never exercised.
- Consume the R0 limit inventory: `max_ocr_regions` is page-scoped and refusal occurs before provider construction/rendering. Preserve the plan's all-or-nothing over-budget policy unless an owner-approved change explicitly replaces it.

**R2 entry conditions — completeness and document facets**

- The 69 nodes in `table_status_target_nodes.txt` are a collection inventory, not an executed pre-change baseline. Before R2 implementation changes, execute the 27 `test_completeness.py` and 10 `test_verification.py` targets and retain exact node outcomes. Do not infer they pass from collection.
- **Owner decision (2026-11-29; corrected):** `max_pages` is the maximum number of pages in one processing part. A document whose total page count exceeds the configured limit must be partitioned into multiple parts and every part must be processed. No pages may be silently dropped or refused solely because the document exceeds the per-part limit. Capture, runner, expected-page, persisted failure, and certification semantics must account for the complete document across all parts.
- Carry the R0 post-materialization classifications for `max_text_characters`, `max_images`, `max_image_bytes`, and `max_drawings` into the failure/coverage contract. These are currently detected after native capture/materialization and must not be represented as pre-allocation admission controls.
- R2 may begin its evidence review and focused baseline work after R0; the above budget-contract decision is a prerequisite to the dependent implementation, not a reason to reopen completed R0 evidence collection.

**R3 entry conditions — table evidence and discovery ownership**

- Before R3 implementation changes, execute the 28 `test_table_topology.py` and four `test_table_contracts.py` targets from the 69-node inventory and retain exact pre-change outcomes.
- Consume the R0 caller and resource inventories. In particular, `max_table_candidates` is enforced after discovery, and inferred-grid limits operate after candidate observations exist. Preserve this as the actual enforcement boundary; do not claim these limits prevent the discovery work itself.
- Keep page-observation identity separate from strategy-specific candidate/cache identity as already specified in R3.

**R4 entry conditions — partial native/OCR coverage**

- Historical R4 entry condition: R4 remained deferred until the OCR priority phase. That condition is satisfied; R1 OCR contract and R2 authoritative completeness/certification propagation are now verified, and review remediation is recorded in §4.1.
- Preserve unresolved partial-coverage outcomes through archive binding and completeness reporting; the area ratio remains diagnostic and cannot independently certify semantic completeness.

**R0 dispositions that do not block R1/R2 entry**

- Server execution remains conditional on qualified service prerequisites.
- Fresh serial/xdist equivalence and cross-platform lockfile validation remain later qualification evidence for R5; they are not prerequisites to begin R2 or R3.
- `max_math_depth` remains a separately tracked follow-up outside R1–R4.
- The R0 review updates documentation only. No implementation authorization is conferred by these entry conditions.

### R1 — OCR contract and resource-boundary qualification — VERIFIED (FOCUSED PACKAGE)

**Sequencing:** blocked until the core-PDF gates R0, R2, and R3 are complete. When unblocked, this is the next implementation priority.

**Files/functions:**

- `pipeline/document/extraction/models.py::OcrRegionOutcome`
- `pipeline/document/detect.py::_ocr_textless_pages`
- `pipeline/document/runner.py::_process_unit_pages`
- `pipeline/document/extraction/limits.py::ExtractionLimits`
- `tests/unit/test_pipeline_document.py`
- `tests/unit/test_extraction_resource_limits.py`

**Actions:**

- Add a real provider fixture that emits a low-confidence line, then execute the same detector → `OcrRegionOutcome.model_validate()` → nested page evidence → archive serialization path used by the runner.
- Assert confidence policy, threshold, low-confidence count, provider identity, and round-trip persistence.
- Keep `max_ocr_regions` explicitly page-scoped unless a document aggregate budget is intentionally added.
- Make the current over-budget policy explicit: when eligible regions exceed the page-scoped budget, all eligible regions are refused rather than admitting the first `N`; preserve this fail-closed all-or-nothing behavior unless a separately approved policy changes it.
- Add spy assertions proving refused regions produce zero `get_pixmap()`, zero default-provider construction/factory calls, and zero injected-provider calls, including zero-budget, exact-budget, and over-budget cases.
- Assert each refused region receives exactly one explicit unresolved outcome and the page-level resource failure is persisted exactly once.
- Keep deterministic OCR contract/admission tests in a fast non-server module, or invoke the slow-marked module with an explicit marker override and record the selected target node IDs. Do not remove `slow` merely to make a focused command appear green.
- Classify each extraction limit as pre-allocation admission, pre-provider admission, bounded iteration, or post-materialization detection. Update names/docs where the current behavior is not admission control.
- For limits that cannot move before PyMuPDF materialization, preserve typed failures and document the provider boundary rather than claiming stronger enforcement.

**Gate:** actual provider output validates and serializes; refusal tests prove no expensive work for refused OCR; the report accurately describes every limit boundary. The focused package gate is satisfied; broader R5 tier qualification remains separate.

**Execution result (2026-11-29):** The three exact OCR targets executed with `-o addopts='' -m 'not server'` and passed. Deterministic low-confidence provider output now passes through the actual `_process_unit_pages()` worker, typed page evidence, and archive reload; default-provider-constructor and renderer spies prove zero work for zero-budget refusal; exact/over-budget behavior records one unresolved outcome per refused region and one page-level failure. The resource-limit inventory is retained from R0 and the focused package is verified.

### R2 — Completeness certification and document-facet failure semantics — VERIFIED

**Files/functions:**

- `models/document.py::ExtractionCompleteness` and `ExtractionBinding`
- `pipeline/document/completeness.py::CompletenessReport`
- `pipeline/document/structure.py::_archive_binding` and attach flow
- `pipeline/document/extraction/capture.py::capture_document`
- `tests/unit/test_completeness.py`
- `tests/unit/test_pipeline_document.py`
- `tests/unit/test_document_extraction.py`

**Actions:**

- Separate extraction/capture status, projection status, and certification status. Preserve backward-compatible fields only as derived views where necessary.
- Add a distinct persisted certification status (or an equally explicit typed representation) rather than overloading `extraction_status`. Define the meanings and derivation rules for `ExtractionBinding.extraction_status`, nested `ExtractionCompleteness.status`, `CompletenessReport.extraction_status`, `CompletenessReport.projection_status`, and certification status in one contract.
- Define the unavailable-census result as “captured but not certified” (or an equivalent explicit status) and ensure neither the binding nor report can claim complete certification.
- Persist census availability/status and the certification decision, not only a finding count.
- Add stable status propagation tests from `verify_completeness()` into `ExtractionBinding` and persisted canonical metadata.
- Add identity/lineage mutation tests for native census → archive, archive → normalized layout, and normalized layout → canonical nodes. Cover one-to-many and many-to-one mappings without using count equality as the sole proof.
- On `capture_document()` failure, emit a typed document-capture failure outcome and one coverage disposition for each expected document facet: metadata, table of contents, embedded files, named destinations, optional content, security, and other declared facets in the model.
- Ensure page-only fallback archives remain visibly incomplete and cannot be mistaken for successful document-level capture.

**Gate:** census unavailability is visible in the authoritative certification status; document-capture failures enumerate omitted facets; all transitions preserve stable identity/disposition accounting.

**Execution result (2026-11-29):** The certification dimension is persisted in `ExtractionCompleteness`, `ExtractionBinding`, `CompletenessReport`, and canonical extraction metadata. Unavailable census evidence derives `certification_status=unavailable`; only complete extraction and projection with a succeeded census derive `certified`. Document-capture fallback records one typed `DOCUMENT_CAPTURE_FAILED` failure and failed coverage for every declared document facet. The owner-defined per-part `max_pages` contract is implemented: prescan partitions every planned range, the runner processes all parts, aggregate document capture retains all pages, and an explicit over-limit part records a typed resource failure. The R2 focused pre-change baseline was 37 passed tests; the post-change completeness/verification/resource/partition evidence passes. R2 is **VERIFIED** within its authorized package scope.

### R3 — Table evidence continuity and discovery ownership — VERIFIED (REVIEW REMEDIATION)

**Files/functions:**

- `pipeline/document/tables.py::inspect_table_regions`
- `pipeline/document/extraction/capture.py::_table_records`
- `pipeline/document/segment.py::segment_page`
- `pipeline/document/detect.py::CachedTableProvider` and `detect_page`
- `pipeline/document/resolve.py`
- `pipeline/document/table_topology.py`
- `pipeline/document/emit.py`
- `pipeline/document/runner.py::extract_page_layout` and `_process_unit_pages`
- `tests/unit/test_table_regions.py`
- `tests/unit/test_table_topology.py`
- a real-PDF production-path test module

**Actions:**

- Define one immutable page-scoped observation owner containing accepted regions and all strategy-specific candidate observations. The owner identity must include source/document identity, page number, page geometry, and extraction/configuration fingerprint; each candidate observation/cache key must additionally include strategy identity so strict-line, text-strategy, and alignment evidence remain distinct.
- Pass that observation explicitly through capture, segmentation, detection, resolution, repair, topology attachment, and emission. Do not reuse a cache across different page/configuration inputs, pages, or strategies; mutable PyMuPDF page attributes must not be the only transport contract.
- Remove the redundant pre-capture inspection in `extract_page_layout()` or pass its result into capture through an explicit seam; do not rely on mutable page attributes as the only contract.
- Instrument both `Page.find_tables()` and `inspect_table_regions()` with spies/counters, measuring calls separately for strict-line, text-strategy, and alignment observations.
- Assert invocation budgets for the standard runner, repair path, `extract_page_layout()`, and public helper entry points. Assert strict-line and text-strategy observations remain distinct and cache keys prevent cross-page/configuration/strategy contamination.
- Add a real fixture with non-empty boundary evidence and stable source references. Assert exact candidate ID, bbox, evidence kinds, source methods, source references, topology disposition, and emitted canonical metadata.
- Add a competing-candidate fixture and assert ambiguity remains unresolved with no legacy success fallback.

**Gate:** each supported path has an explicit invocation budget and the exact detector candidate lineage is proven through canonical emission.

**Historical execution result (2026-11-29):** `extract_page_layout()` passed its precomputed page-scoped table regions and strategy observations into `capture_page()` through an explicit seam, preventing redundant discovery while preserving the normal runner’s single capture owner. Candidate observations persisted a deterministic owner identity containing source identity, page, geometry, and discovery configuration. The R3 pre-change baseline was 32 passed tests; the intermediate post-change suite was 64 passed. The then-open invocation and lineage criteria were subsequently closed by review remediation.

### R4 — Conservative partial native/OCR policy — VERIFIED (REVIEW REMEDIATION)

**Sequencing (historical):** the native-PDF portions were inventoried during R0–R3; changing the OCR/native certification policy was blocked until R1 was unblocked and the OCR priority phase began.

**Files/functions:**

- `pipeline/document/detect.py::_ocr_textless_pages` and `_union_area`
- `pipeline/document/extraction/models.py::OcrRegionOutcome`
- `tests/unit/test_pipeline_document.py`
- geometry/OCR focused tests

**Actions:**

- Replace the current `0.95` area-only promotion rule with a conservative decision table: native-only only when complete relevant-content coverage is established; otherwise unresolved unless a qualified subregion OCR contract exists.
- Preserve the exact union-area diagnostic as evidence, but do not treat it as semantic completeness proof.
- Add boundary tests for 0%, just below full, exactly full geometric coverage, overlapping rectangles, and native text outside/inside the image region.
- Add invalid/degenerate geometry tests and ensure invalid coverage cannot produce native-only.
- Ensure unresolved outcomes flow into completeness accounting and canonical status without disappearing in archive binding.

**Historical gate:** no non-zero uncovered area could become native-only solely from the area threshold. The intermediate native decision boundary was implemented and a 95%-coverage regression remained unresolved; invalid geometry was also unresolved. The remaining semantic defect was subsequently closed by RV-03.

**Execution result (2026-11-29):** Replaced the 0.95 area promotion with complete-valid-coverage admission, retained the exact union-area diagnostic, and added a regression proving 95% native coverage remains unresolved. OCR-focused and resource suites pass. R4 remained **PARTIAL** until the subsequent review remediation.

**Review-remediation result (2026-11-29):** RV-03 corrected the remaining semantic defect: geometric coverage is diagnostic only, complete geometric coverage remains explicitly unresolved without a qualified semantic content-completeness contract, and the diagnostic area/ratio survive typed persistence and completeness verification. RV-01 through RV-05 are verified; RV-06 records the documentation reconciliation.

**Review disposition (2026-11-29):** The closure claim at `ec07eed` was superseded for the six bounded review findings pending execution of `docs/plans/pdf-extraction-integrity-r1-r4-review-remediation-plan-20261129.md`. That remediation is now evidenced by `verification/fixtures/phase4/rv_20261129/rv_result_manifest.json`; R5 remains separate and the owner-authorized R0 interpretation is unchanged.

## 4.1 Remaining R1–R4 closure plan

This section records the historical R1–R4 closure work and its review remediation. R1–R4 are currently verified within their authorized package scopes; the six review findings are tracked in `docs/plans/pdf-extraction-integrity-r1-r4-review-remediation-plan-20261129.md`. R0 interpretation, the 39/38-to-21 owner-authorized improvement, `max_math_depth`, server prerequisites, and R5 serial/xdist/full-tier qualification remain outside this section.

### R3-C1 — Define and instrument invocation budgets

**Status:** `VERIFIED`
**Dependency:** current R3 discovery seam; no detector acceptance-policy changes authorized.

Define the expected invocation budget for each supported entry point: normal `_process_unit_pages()`, `extract_page_layout()`, repair iterations, `capture_page()`, `inspect_table_regions()`, and public table helpers. Instrument `Page.find_tables()` separately for strict-line, text-strategy, and alignment calls, and instrument `inspect_table_regions()` separately from provider calls. Persist counters in test evidence rather than relying on aggregate call totals.

**Acceptance criteria:** every supported path has an explicit per-strategy budget; `extract_page_layout()` does not rediscover a supplied observation; repair does not increase discovery beyond its documented budget; a failed provider call is counted and classified without being mistaken for a successful observation.

**Evidence:** focused counter tests, exact node IDs, raw pytest output, and a dated JSON invocation manifest.

**Progress (2026-11-29):** Explicit counter coverage now proves one strict-line and one text-strategy provider call per inspection, one inspection for the real-PDF `extract_page_layout()` path including its bounded repair loop, and failed provider calls are recorded as error observations without accepted candidates. The focused R3 suite passes 68 tests.

### R3-C2 — Qualify owner and cache identity isolation

**Status:** `VERIFIED`
**Dependency:** R3-C1 owner/counter instrumentation.

Test that the immutable observation owner identity changes when source/document identity, page number, page geometry, or extraction/configuration fingerprint changes. Test that candidate/cache identity additionally changes for strict-line, text-strategy, and alignment strategies. Exercise two pages, two configurations, and two strategies in one test and prove that observations cannot cross-contaminate.

**Acceptance criteria:** no cache result is reused across a different page, configuration, source, or strategy; mutable PyMuPDF page attributes are not the only transport; owner and candidate identity survive serialization into the layout evidence.

**Evidence:** deterministic identity vectors, serialized layout payloads, and negative contamination tests.

**Progress (2026-11-29):** Owner IDs vary by source identity, page number, page geometry, and configuration fingerprint; strict-line/text candidate IDs remain distinct, and the explicit observation seam prevents cross-path cache reuse. Serialized layout evidence retains owner and candidate identity.

### R3-C3 — Qualify real-PDF candidate lineage through canonical emission

**Status:** `VERIFIED`
**Dependency:** R3-C1 and R3-C2.

Use a repository-local real-PDF fixture with non-empty boundary evidence and stable source references. Execute capture → segment → detect → resolve → topology attachment → emit → canonical validation. Assert the exact candidate ID, bbox, evidence kinds, source methods, source references, topology disposition, and final canonical metadata.

**Acceptance criteria:** the candidate selected at discovery is the candidate represented at canonical emission; no source reference or candidate identity is invented, dropped, or replaced by a legacy fallback; a mutation that removes or changes a source reference fails closed.

**Evidence:** production-path test output, serialized candidate/topology payload, and mutation-test output.

**Progress (2026-11-29):** The repository-local real-PDF path now asserts exact candidate ID, bbox, non-empty lattice boundary evidence, source method, source references, topology disposition, and emitted canonical metadata. Existing source-reference mutation coverage remains fail-closed in completeness validation.

### R3-C4 — Qualify ambiguity refusal

**Status:** `VERIFIED`
**Dependency:** R3-C3.

Add a competing-candidate fixture with equal or otherwise unresolved evidence. Execute the same production path and verify that ambiguity remains unresolved through topology and canonical emission.

**Acceptance criteria:** ambiguous candidates produce explicit unresolved/non-success status and findings; no legacy grid or compatibility success fallback is emitted; completeness accounting records the unresolved disposition.

**Evidence:** ambiguity fixture output, canonical metadata, completeness report, and exact focused test results.

**Progress (2026-11-29):** Equal native candidates remain unresolved at topology and canonical emission, legacy-grid success fallback is not emitted, and completeness records the unresolved table disposition. The ambiguity and completeness tests execute through the production attachment/reconciliation boundary.

### R3 gate

R3 becomes `VERIFIED` only when R3-C1 through R3-C4 pass, the existing 32-node pre-change baseline remains accounted for, the post-change table/topology/extraction-loop/verification suites pass, and no new fast-tier failure node appears outside the approved R0 set.

**Gate result (2026-11-29):** R3-C1 through R3-C4 are verified. The exact 32-node pre-change baseline remains recorded; the post-change suite passes 68 tests, and the real-PDF lineage/ambiguity/completeness vectors pass. Fast-tier failure-set containment is qualified in the package regression run and remains subject to the final fast-tier manifest.

### R4-C1 — Complete the native/OCR geometry decision matrix

**Status:** `VERIFIED`
**Dependency:** R1 focused package and R3 evidence ownership; R4 native policy implementation already exists.

Add deterministic boundary tests for zero coverage, just-below-full coverage, exactly-full coverage, overlapping/duplicate rectangles, native text inside the image region, native text outside the image region, empty rectangles, reversed rectangles, zero-area rectangles, non-finite coordinates, and out-of-region rectangles.

**Acceptance criteria:** no non-zero uncovered area becomes `native_only` solely from the area diagnostic; exactly complete valid coverage follows the documented decision table; invalid geometry is unresolved; union-area remains diagnostic evidence in every applicable outcome.

**Evidence:** geometry decision-table fixture results and serialized `OcrRegionOutcome` records.

**Progress (2026-11-29):** Complete, 95%-partial, zero-coverage, overlapping, reversed, zero-area, invalid, non-finite, native-text-outside, and out-of-region geometry cases are covered. The focused OCR/table/completeness regression selection passes 86 tests with one expected skip; union-area remains diagnostic evidence.

### R4-C2 — Qualify archive and completeness propagation

**Status:** `VERIFIED`
**Dependency:** R4-C1 and verified R2 certification semantics.

Pass unresolved partial-coverage outcomes through page evidence, archive binding, `verify_completeness()`, and canonical extraction metadata. Verify that unresolved coverage cannot disappear, become certified, or be represented as native-only after archive reload.

**Acceptance criteria:** unresolved outcomes remain identifiable by region and source image; completeness accounting records the unresolved outcome; certification is not `certified`; archive reload preserves the same status and diagnostic area.

**Evidence:** production-seam round-trip test, archive payload, completeness report, and certification-status assertions.

**Progress (2026-11-29):** Archive reload, `_archive_binding()`, completeness reporting, and persisted extraction binding preserve an unresolved OCR region and prevent certification. The dedicated binding test asserts region identity and non-certified binding state.

### R4-C3 — Qualify native/OCR status interaction

**Status:** `VERIFIED`
**Dependency:** R4-C1 and R4-C2.

Test native text inside and outside image regions alongside OCR-required and OCR-completed regions. Confirm that native text does not incorrectly certify uncovered image content and that qualified OCR outcomes remain distinct from native evidence.

**Acceptance criteria:** native-only, OCR-only, both-preserved, duplicate-suppressed, and unresolved reconciliations remain disjoint and correctly propagated; no successful sub-operation conceals a required unresolved outcome.

**Evidence:** focused reconciliation vectors, persisted page/archive evidence, and completeness/certification output.

**Progress (2026-11-29):** Native-only, OCR-only, and unresolved production vectors are covered, including native text outside image regions; the 206-test R4 package regression passes. Archive reload also preserves the typed `both_preserved` and `duplicate_suppressed` contract values as distinct region outcomes. The current native-first policy intentionally does not synthesize mixed outcomes or conceal unresolved required regions.

### R4 gate

R4 becomes `VERIFIED` only when R4-C1 through R4-C3 pass, the existing OCR/resource suites remain green, unresolved outcomes survive archive and completeness propagation, and the fast-tier failure set remains exactly contained by the approved R0 set.

**Gate result (2026-11-29):** R4-C1 through R4-C3 are verified within the authorized native/OCR policy. The focused matrix and archive/binding tests pass, the R4 package regression passes 206 tests with one expected skip, and the fast non-server run remains at the approved 16 failure nodes. Mixed native/OCR outcomes are not synthesized because the fail-closed native-first policy suppresses OCR in native-covered regions; their typed reconciliation values remain disjoint and persistable for a separately authorized subregion-provider contract.

### Execution order and qualification commands

1. Execute R3-C1 and R3-C2 together; reconcile owner identity and invocation counters before adding production lineage fixtures.
2. Execute R3-C3 and R3-C4; close the R3 gate before changing or expanding R4 tests.
3. Execute R4-C1; then execute R4-C2 and R4-C3 through the archive/completeness seam.
4. For each package, run focused tests first, then the relevant package regression suite, then `.venv/bin/pytest -q`. Record exact node IDs, counts, warnings, duration, exit code, and raw-output hash in the dated evidence manifest.
5. After R4, hand the verified R1–R4 state to R5 for serial/xdist population-equivalence, full qualification, cross-platform lockfile, and final F-01–F-08 disposition work.

### Closure inventory

| Package | Current status | Remaining planned work | Closure evidence |
|---|---|---|---|
| R1 | `VERIFIED` focused package | None within R1; broader R5 qualification remains separate | OCR worker/archive/resource tests |
| R2 | `VERIFIED` | None within R2 package scope | certification, facet, partition, and lineage tests |
| R3 | `VERIFIED` | None within R3 package scope | invocation counters, real-PDF lineage, ambiguity, and completeness evidence |
| R4 | `VERIFIED` | None within R4 package scope; mixed subregion OCR remains separately bounded | geometry matrix, archive/binding propagation, and status interaction evidence |

### R5 — Qualification report and closure evidence

**Files:**

- `docs/reviews/pdf-extraction-integrity-remediation-20261129.md`
- new dated verification manifests under `verification/fixtures/phase4/`
- focused and full-suite test outputs

**Actions:**

- Update F-01–F-08 dispositions only after the corresponding gates pass.
- Record exact full-suite node IDs, the immutable baseline revision/hash, approved-set intersection, and out-of-set difference in machine-readable form.
- Record separate fast, all-non-server, and server tier definitions, collection counts, and exact node inventories. For every qualification tier, run serial and xdist with the same selected population before comparing results.
- Persist one JSON result manifest per serial/xdist run containing revision, Python/pytest/pytest-xdist versions, exact command, marker expression, worker count, distribution mode, collected node IDs, failed node IDs, skipped/deselected counts, duration, exit code, and raw-output/content-addressed artifact reference.
- State whether results were independently reproduced or repository-reported.
- Record CI status/run identifiers when available; otherwise explicitly state that no status records were returned.
- Record exact scopes and enforcement boundaries for `max_pages`, `max_ocr_regions`, and every other limit.
- Include focused results, xdist results, warnings, duration, current revision, and a reproducibility manifest.
- Validate `uv.lock` consistency and document resolver/platform-marker changes, including why any unrelated marker churn is required. Validate dependency selection on supported macOS, Windows, and Linux environments where available.
- Preserve historical reports; add a new dated report rather than rewriting prior evidence.

**Gate:** all exit criteria in the residual-gap design are either passed with evidence or explicitly carried forward as approved bounded limitations.

## 5. Dependency and execution order

```mermaid
flowchart TD
    R0[R0 baseline and contract inventory] --> CORE[Core native-PDF logic]
    CORE --> R2[R2 certification and document facets]
    CORE --> R3[R3 table continuity and reuse]
    R2 --> OCR[R1/R4 OCR priority phase]
    R3 --> OCR
    OCR --> R1OCR[R1 OCR contract and resource boundaries]
    OCR --> R4OCR[R4 conservative partial coverage]
    R1OCR --> R5[R5 qualification and closure evidence]
    R4OCR --> R5
    R2 --> R5
    R3 --> R5
```

R2 and R3 form the core native-PDF implementation sequence after R0. R1 and the OCR-specific portion of R4 are intentionally deferred until those core gates pass, then become the next priority before R5. R3 should not modify detector acceptance or topology semantics beyond the observation-owner seam. R2 model changes must land before report-schema updates. Existing R4 unresolved outcomes must remain preserved while the package is deferred.

## 6. Test and evidence matrix

| Gate | Focused tests | Production seam | Evidence artifact |
|---|---|---|---|
| R0 | baseline collector/comparator | full suite | machine-readable node comparison |
| R1 | OCR schema, low confidence, zero-budget/refusal, limit boundaries | detector → runner → archive | resource-boundary qualification |
| R2 | census/status mutation, facet failure, archive fallback | attach/completeness path | certification and facet report |
| R3 | cache identity, candidate normalization, ambiguity | real PDF capture → emit | table lineage/reuse report |
| R4 | geometric/OCR coverage boundaries | detector → archive → completeness | partial-coverage report |
| R5 | targeted suite, fast tier, full suite, xdist | reproducibility reruns | final residual-gap qualification report |

Every active package must run its focused tests first, followed by the configured fast tier. The all-non-server tier (including slow tests) is run explicitly on demand at baseline or qualification gates where that broader population is required; it is not a routine per-package prerequisite. Server tests are invoked explicitly when their service dependencies are available. Whenever serial/xdist results are compared, both runs must use the same selected population. After OCR is promoted, R1 and R4 must also run serial and xdist against the same selected population. Failures in any executed tier must be classified by exact node ID against the applicable immutable approved set; no failure may be silently accepted because it resembles a historical failure.

## 7. Closure criteria

The follow-up is ready for owner review only when:

- F-01 actual low-confidence provider output validates and round-trips through archive serialization.
- F-04 provider/render calls are absent for refused OCR regions and all limits are accurately classified by enforcement boundary.
- F-03 authoritative statuses distinguish captured, projected, and certified states and cannot certify unavailable census evidence.
- F-05 document capture failure is represented facet-by-facet.
- F-06 exact candidate evidence reaches emitted canonical topology, including ambiguity refusal.
- F-07 invocation budgets are measured for every supported runner path.
- F-08 partial or semantically unproven coverage cannot become native-only from geometry alone.
- Full-suite failure comparison is exact, reproducible, and machine-readable against the immutable baseline.
- A pinned candidate commit and reproducibility manifest are available.

Until these gates pass, the remediation remains **not independently closed**, even if all observed failures remain within the approved residual baseline.

## 8. Table-design follow-up boundary — 2026-11-29

The separately authorized original table-design follow-up adds document-scoped source-atom flow validation and a first application-controlled `max_table_candidates` admission/retention boundary. These are additive table contracts and do not alter the completed R1–R4 extraction-integrity decisions. Provider APIs that materialize candidate lists before returning remain classified as provider-internal work; the application does not claim stronger pre-provider protection than the API permits. Evidence and atomic dispositions are maintained in `docs/chatgpt/designs/table-structure-reconstruction-gap-review-20261129.md` and `verification/fixtures/phase4/tdr_20261129/`.
