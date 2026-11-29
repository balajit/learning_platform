# PDF Extraction Integrity Remediation — 2026-11-29

## Baseline

- Review specification: `docs/chatgpt/pdf-extraction-integrity-remediation-29112026.md`.
- Implementation baseline: `183afd4`.
- Current branch includes the subsequent remediation changes; historical P0–P4 evidence remains preserved.
- Approved immutable 38-failure classification remains unchanged.

## Finding disposition

| Finding | Current disposition | Evidence |
|---|---|---|
| F-01 OCR schema mismatch | Closed for the qualified path | Strict `OcrRegionOutcome` validation now declares producer confidence metadata; real detector outcomes validate and preserve the fields through serialization. Production runner and admission tests pass. |
| F-02 OCR persistence location | Fixed | Runner now updates nested `PageExtraction.ocr_regions`, preserves all other evidence fields, and persists the nested outcome in page extraction JSON. Production OCR-limit test verifies round-trip presence. |
| F-03 Completeness/census reconciliation | Fixed for unavailable-census state | `verify_completeness()` distinguishes unavailable census from a successful zero census and records `native_census_availability` as a failed finding. Structure passes explicit census status. |
| F-04 Resource admission | Partially fixed and bounded | Prescan/unit page admission is clamped by `max_pages`; table candidate/inference limits refuse before topology acceptance; OCR admission refuses before provider construction/rendering; existing capture limits retain typed outcomes. Provider APIs that eagerly materialize complete collections remain documented limitations. |
| F-05 Document capture lifecycle | Implemented at archive binding | Archive binding now captures document-level facets through `capture_document()` and merges persisted page evidence into the same `DocumentExtraction` aggregate. |
| F-06 Table candidate continuity | Fixed for qualified paths | Candidate identity/evidence is normalized, routed through shared reconciliation, contract-validated, and retained on page layout/topology outcomes. |
| F-07 Table detection reuse | Partially fixed | Detect, resolve, and repair paths reuse page-scoped table regions through `CachedTableProvider`; capture/segment discovery remains a separate provider boundary requiring further instrumentation if full invocation elimination is required. |
| F-08 Partial native/OCR coverage | Explicitly bounded | Partial native coverage now produces an explicit unresolved OCR disposition instead of claiming native-only coverage. Sub-region OCR promotion remains unsupported and is not silently treated as complete. |

## Focused validation

```text
.venv/bin/pytest -q tests/unit/test_completeness.py tests/unit/test_pipeline_document.py::test_runner_ocr_region_limit_below_exact_and_over tests/unit/test_verification.py tests/unit/test_table_topology.py tests/unit/test_table_contracts.py
72 passed, 6 warnings
```

## Full-suite regression

```text
.venv/bin/pytest -q
21 failed, 1714 passed, 15 skipped, 12 deselected, 14 warnings
```

All 21 failures remain within the approved immutable 38-failure baseline. No new out-of-set regression was introduced by the remediation changes.

## Remaining bounded limitations

- F-04 still has provider-level eager-materialization limitations where PyMuPDF APIs do not expose bounded iteration.
- F-07 still requires invocation-count instrumentation and complete capture/segment discovery reuse to claim zero redundant table discovery across every stage.
- F-08 does not promote partial image-region OCR into canonical content; it records an explicit unresolved outcome until a qualified sub-region OCR path exists.

These limitations remain visible and do not authorize a completeness or canonical-success claim beyond the qualified scope.
