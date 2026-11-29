# Sample Code Change Request — OCR Contract and Resource Admission

**Date:** 2026-11-29  
**Target branch:** `feat/pdf-extraction-integrity-reconstruction`  
**Reviewed commit:** `92aae31`  
**Related design:** `docs/chatgpt/designs/pdf-extraction-integrity-residual-gaps-29112026.md`  
**Purpose:** Surgical code-change instructions for the remaining OCR schema and OCR admission defects.

This is a Git-change-format implementation request for the coding agent. Revalidate the current HEAD before applying. Do not copy code blindly if newer contracts have superseded the referenced implementation.

---

## Change 1 — Make the strict OCR outcome schema match the producer

**File:** `src/learning_platform/pipeline/document/extraction/models.py`  
**Target:** `OcrRegionOutcome`

### Current defect

`detect._ocr_textless_pages()` adds `confidence_threshold`, `confidence_policy`, and `low_confidence_count` to OCR outcome dictionaries. `OcrRegionOutcome` does not declare these fields and inherits strict `extra="forbid"` validation. The production runner calls `OcrRegionOutcome.model_validate()` on detector outcomes.

### Required change

Add explicit typed fields to `OcrRegionOutcome`:

- `confidence_threshold: float | None = None`
- `confidence_policy: str | None = None`
- `low_confidence_count: int = 0`

Use the repository's preferred constrained types/validators if already established for confidence ranges and non-negative counts. If the accepted confidence policy is a finite set, define a `Literal` or enum rather than an unrestricted string. Do not loosen `EvidenceModel.extra="forbid"`.

Review whether the policy and threshold should be populated for every provider outcome or only provider-backed outcomes. Keep deterministic serialization and backward-compatible optional defaults for existing archived evidence, if the archive schema policy allows it. If a schema-version increment is required, follow the repository's pinned schema/version policy; do not silently reinterpret older records.

### Required regression tests

**File:** `tests/unit/test_pipeline_document.py`

Add tests that:

1. Produce a real low-confidence OCR result through `detect_page()`.
2. Validate every produced dictionary with `OcrRegionOutcome.model_validate()`.
3. Assert `confidence_threshold`, `confidence_policy`, and `low_confidence_count` survive `model_dump(mode="json")`.
4. Exercise the same low-confidence result through the production runner, not a fake detector replacement.
5. Verify the serialized page extraction and archive reload preserve the fields.
6. Verify native-only, OCR-empty, OCR-failed, and intentionally-excluded outcomes also validate.

Do not use a fake `detect_page` outcome as the only runner test.

---

## Change 2 — Enforce OCR region budget before rendering/provider invocation

**Files:**

- `src/learning_platform/pipeline/document/detect.py`
- `src/learning_platform/pipeline/document/runner.py`
- `src/learning_platform/pipeline/document/extraction/limits.py` (only if a documented scope field or aggregate budget is needed)
- `tests/unit/test_pipeline_document.py`

### Current defect

The current sequence performs OCR rendering and provider execution inside `detect_page()` / `_ocr_textless_pages()`. `_process_unit_pages()` checks `max_ocr_regions` only after `detect_page()` has returned and after it validates/stores the outcomes. That is an after-the-fact counter, not an admission control.

### Required change

1. Extend the detector entry point with an optional `limits: ExtractionLimits | None` argument, or pass a narrowly scoped OCR budget object. Preserve existing callers with an explicit default.
2. Thread the same configured limits through every production caller, including the repair/verification runner and standard `_process_unit_pages()` path.
3. In `_ocr_textless_pages()`, calculate the eligible OCR regions before:
   - constructing the default OCR provider;
   - calling `page.get_pixmap()`;
   - calling `ocr_region()` or `ocr_region_with_confidence()`.
4. Define `max_ocr_regions` as a per-page limit unless a separate document-wide aggregate budget is deliberately implemented. Document this scope in `ExtractionLimits` and the qualification report.
5. If eligible regions exceed the budget, do not process the refused regions. Add deterministic `OcrRegionOutcome` entries with:
   - `status="unresolved"`;
   - `reconciliation="unresolved"`;
   - detail identifying `RESOURCE_LIMIT_EXCEEDED` and the configured/observed values;
   - no fabricated OCR text or confidence;
   - provider identity omitted if no provider was instantiated/called.
6. Add an `ExtractionFailure` or equivalent typed failure to page evidence with `code="RESOURCE_LIMIT_EXCEEDED"`, `stage="ocr_admission"`, page number, configured limit, observed eligible count, and `recoverable=False`.
7. Remove the post-provider `max_ocr_regions` check in `_process_unit_pages()` once the admission decision is owned by the detector/OCR stage. Do not leave two contradictory checks with different semantics.
8. Ensure the same OCR outcomes are persisted into nested `PageExtraction.ocr_regions` as already implemented.

If the policy is to process only the first N eligible regions rather than refuse all eligible regions, specify deterministic ordering and explicitly mark the remainder refused. Do not silently truncate.

### Required tests

Use spies/counters on both `page.get_pixmap()` and the OCR provider:

- limit unset: all eligible regions are processed;
- eligible count below limit: all eligible regions processed;
- eligible count exactly equal to limit: all processed;
- eligible count above limit: refused regions produce outcomes, and no renderer/provider calls occur for refused work;
- provider construction is not performed when all OCR work is refused;
- mixed native-only and OCR-required figures count only eligible OCR-required regions;
- multiple pages establish that the configured scope is per-page;
- both production runner paths pass the same limits;
- archive reload preserves resource refusal outcomes;
- completeness cannot report a refused page as fully OCR-complete.

The over-limit test must assert provider/render call counts are zero for refused regions. Merely asserting that a failure record exists is insufficient.

---

## Change 3 — Reconcile resource-limit reporting with actual enforcement

**Files:**

- `src/learning_platform/pipeline/document/extraction/capture.py`
- `src/learning_platform/pipeline/document/extraction/limits.py`
- `tests/unit/test_extraction_resource_limits.py`
- `docs/reviews/pdf-extraction-integrity-remediation-20261129.md`

### Required change

Inventory each limit and label its enforcement boundary:

- pre-allocation;
- incremental;
- pre-provider;
- post-materialization detection;
- unsupported by provider API.

Do not report post-materialization counting as admission control.

At minimum, retain current typed failures while documenting that text, image payload bytes, drawing count, and table cell count are currently observed after their source collections/payloads are materialized. Implement bounded iteration or early refusal only where PyMuPDF exposes a safe mechanism. Where it does not, document the limit honestly and evaluate process-level memory/time isolation separately.

For each limit, record its scope (document/page/provider invocation), units, refusal behavior, and whether partial evidence is retained. Keep `max_pages` semantics consistent between prescan, unit planning, and production page processing.

### Required tests

- For every claimed pre-allocation/pre-provider limit, prove the downstream operation is not invoked after refusal.
- For post-materialization limits, assert the result is classified as detection/refusal after materialization and is not described as bounded allocation.
- Verify a resource-unsafe result cannot receive a clean completeness certification.

---

## Change 4 — Update remediation report truthfully

**File:** `docs/reviews/pdf-extraction-integrity-remediation-20261129.md`

Update F-01 to remain open until the real provider result passes strict model validation and archive round-trip.

Correct the F-04 disposition: OCR admission is currently after provider/render execution. Mark it open until Change 2 is implemented and provider-call-count tests pass.

Include exact failing test node IDs and a machine-readable comparison against the immutable approved failure baseline. Do not state that there are no new failures without that comparison.

---

## Prohibitions

- Do not set `extra="ignore"` or `extra="allow"`.
- Do not remove confidence metadata from the producer merely to hide the schema mismatch unless an explicit design decision rejects that evidence.
- Do not mock away the OCR producer in the only runner test.
- Do not check the OCR budget after provider execution and call it admission control.
- Do not silently drop refused OCR regions.
- Do not broaden this change into a pipeline rewrite.
- Do not weaken existing tests or change the approved failure baseline.

## Completion evidence

Return:

1. Commit SHA.
2. Exact files/functions changed.
3. Provider/render invocation counts for all OCR budget cases.
4. Strict schema validation and archive round-trip results.
5. Focused and full-suite test results.
6. Updated failure-baseline comparison.
7. Updated residual finding disposition.

No READY claim is permitted while F-01 or F-04 remains open.
