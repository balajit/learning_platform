# PDF Extraction Integrity — Residual Gaps Implementation Plan

**Date:** 2026-11-29  
**Design reviewed:** `docs/chatgpt/designs/pdf-extraction-integrity-residual-gaps-29112026.md`  
**Current implementation:** `89b1c2b`  
**Approved failure baseline:** `verification/fixtures/phase4/full_suite_p2_20261129_classification.md`

## 1. Purpose and decision

This plan converts the residual-gap design into narrow, evidence-driven work packages. The design is directionally correct, but it was written against an earlier revision and is not an exact description of the current tree. The implementation already addresses the typed OCR fields, nested OCR persistence, OCR pre-provider refusal, census propagation into the binding, document-level capture invocation, and shared table-candidate normalization. Those areas still need focused qualification where the design identifies a missing production-path proof.

The remaining implementation work is concentrated in four areas:

1. explicit status and facet semantics for incomplete certification and document-capture failure;
2. actual resource-enforcement boundaries and their documentation;
3. production-path table evidence continuity and discovery invocation budgets;
4. conservative partial native/OCR coverage and machine-checkable qualification evidence.

No pipeline rewrite, detector replacement, assertion weakening, or fixture masking is authorized by this plan.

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
- The approved immutable failure set remains unchanged and is compared by exact node ID.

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
- Generate a machine-readable current failure node set from the full suite and compare it with the immutable 38-node baseline.
- Inventory all callers of `verify_completeness()`, `_archive_binding()`, `capture_page()`, `capture_document()`, `inspect_table_regions()`, `detect_page()`, and `extract_page_layout()`.
- Define the status vocabulary and ownership matrix before changing models.

**Evidence:** dated baseline manifest containing command, revision, exact node IDs, approved-set intersection, out-of-set failures, warnings, and reproduction status.

**Gate:** no implementation package begins until the comparison is machine-checkable and the current residual failures are classified.

### R1 — OCR contract and resource-boundary qualification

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
- Add spy assertions proving refused regions produce zero `get_pixmap()` and zero provider calls, including a zero-budget case.
- Classify each extraction limit as pre-allocation admission, pre-provider admission, bounded iteration, or post-materialization detection. Update names/docs where the current behavior is not admission control.
- For limits that cannot move before PyMuPDF materialization, preserve typed failures and document the provider boundary rather than claiming stronger enforcement.

**Gate:** actual provider output validates and serializes; refusal tests prove no expensive work for refused OCR; the report accurately describes every limit boundary.

### R2 — Completeness certification and document-facet failure semantics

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
- Define the unavailable-census result as “captured but not certified” (or an equivalent explicit status) and ensure neither the binding nor report can claim complete certification.
- Add stable status propagation tests from `verify_completeness()` into `ExtractionBinding` and persisted canonical metadata.
- Add identity/lineage mutation tests for native census → archive, archive → normalized layout, and normalized layout → canonical nodes. Cover one-to-many and many-to-one mappings without using count equality as the sole proof.
- On `capture_document()` failure, emit a typed document-capture failure outcome and one coverage disposition for each expected document facet: metadata, table of contents, embedded files, named destinations, optional content, security, and other declared facets in the model.
- Ensure page-only fallback archives remain visibly incomplete and cannot be mistaken for successful document-level capture.

**Gate:** census unavailability is visible in the authoritative certification status; document-capture failures enumerate omitted facets; all transitions preserve stable identity/disposition accounting.

### R3 — Table evidence continuity and discovery ownership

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

- Define one immutable page-scoped observation owner containing accepted regions and all strategy-specific candidate observations.
- Pass that observation explicitly through capture, segmentation, detection, resolution, repair, topology attachment, and emission. Do not reuse a cache across different page/configuration inputs.
- Remove the redundant pre-capture inspection in `extract_page_layout()` or pass its result into capture through an explicit seam; do not rely on mutable page attributes as the only contract.
- Instrument both `Page.find_tables()` and `inspect_table_regions()` with spies/counters.
- Assert invocation budgets for the standard runner, repair path, `extract_page_layout()`, and public helper entry points. Assert strict-line and text-strategy observations remain distinct.
- Add a real fixture with non-empty boundary evidence and stable source references. Assert exact candidate ID, bbox, evidence kinds, source methods, source references, topology disposition, and emitted canonical metadata.
- Add a competing-candidate fixture and assert ambiguity remains unresolved with no legacy success fallback.

**Gate:** each supported path has an explicit invocation budget and the exact detector candidate lineage is proven through canonical emission.

### R4 — Conservative partial native/OCR policy

**Files/functions:**

- `pipeline/document/detect.py::_ocr_textless_pages` and `_union_area`
- `pipeline/document/extraction/models.py::OcrRegionOutcome`
- `tests/unit/test_pipeline_document.py`
- geometry/OCR focused tests

**Actions:**

- Replace the current `0.95` area-only promotion rule with a conservative decision table: native-only only when complete relevant-content coverage is established; otherwise unresolved unless a qualified subregion OCR contract exists.
- Preserve the exact union-area diagnostic as evidence, but do not treat it as semantic completeness proof.
- Add boundary tests for 0%, just below full, exactly full geometric coverage, overlapping rectangles, and native text outside/inside the image region.
- Ensure unresolved outcomes flow into completeness accounting and canonical status without disappearing in archive binding.

**Gate:** no non-zero uncovered area can become native-only solely from the area threshold.

### R5 — Qualification report and closure evidence

**Files:**

- `docs/reviews/pdf-extraction-integrity-remediation-20261129.md`
- new dated verification manifests under `verification/fixtures/phase4/`
- focused and full-suite test outputs

**Actions:**

- Update F-01–F-08 dispositions only after the corresponding gates pass.
- Record exact full-suite node IDs, the immutable baseline revision/hash, approved-set intersection, and out-of-set difference in machine-readable form.
- State whether results were independently reproduced or repository-reported.
- Record CI status/run identifiers when available; otherwise explicitly state that no status records were returned.
- Record exact scopes for `max_pages`, `max_ocr_regions`, and every other limit.
- Include focused results, xdist results, warnings, duration, current revision, and a reproducibility manifest.
- Preserve historical reports; add a new dated report rather than rewriting prior evidence.

**Gate:** all exit criteria in the residual-gap design are either passed with evidence or explicitly carried forward as approved bounded limitations.

## 5. Dependency and execution order

```mermaid
flowchart TD
    R0[R0 baseline and contract inventory] --> R1[R1 OCR and resource boundaries]
    R0 --> R2[R2 certification and document facets]
    R0 --> R3[R3 table continuity and reuse]
    R1 --> R5[R5 qualification and closure evidence]
    R2 --> R5
    R3 --> R5
    R4[R4 conservative partial coverage] --> R5
```

R1, R2, R3, and R4 may be implemented independently after R0, but each must retain focused evidence before R5. R3 should not modify detector acceptance or topology semantics beyond the observation-owner seam. R2 model changes must land before report-schema updates. R4 must preserve explicit unresolved outcomes.

## 6. Test and evidence matrix

| Gate | Focused tests | Production seam | Evidence artifact |
|---|---|---|---|
| R0 | baseline collector/comparator | full suite | machine-readable node comparison |
| R1 | OCR schema, low confidence, zero-budget/refusal, limit boundaries | detector → runner → archive | resource-boundary qualification |
| R2 | census/status mutation, facet failure, archive fallback | attach/completeness path | certification and facet report |
| R3 | cache identity, candidate normalization, ambiguity | real PDF capture → emit | table lineage/reuse report |
| R4 | geometric coverage boundaries | detector → archive → completeness | partial-coverage report |
| R5 | targeted suite, fast tier, full suite, xdist | reproducibility reruns | final residual-gap qualification report |

Every package must run focused tests first, then the configured fast tier, then the full suite at its gate. Full-suite failures must be classified by exact node ID against the immutable approved set; no failure may be silently accepted because it resembles a historical failure.

## 7. Closure criteria

The follow-up is ready for owner review only when:

- F-01 actual low-confidence provider output validates and round-trips through archive serialization.
- F-04 provider/render calls are absent for refused OCR regions and all limits are accurately classified by enforcement boundary.
- F-03 authoritative statuses distinguish captured, projected, and certified states and cannot certify unavailable census evidence.
- F-05 document capture failure is represented facet-by-facet.
- F-06 exact candidate evidence reaches emitted canonical topology, including ambiguity refusal.
- F-07 invocation budgets are measured for every supported runner path.
- F-08 partial coverage cannot become native-only from an area threshold alone.
- Full-suite failure comparison is exact, reproducible, and machine-readable against the immutable baseline.
- A pinned candidate commit and reproducibility manifest are available.

Until these gates pass, the remediation remains **not independently closed**, even if all observed failures remain within the approved residual baseline.
