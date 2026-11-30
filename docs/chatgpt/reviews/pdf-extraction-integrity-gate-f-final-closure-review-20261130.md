# Gate F — Final Adversarial Closure Review

**Starting commit:** `d409985e0dcfdfc8ee8ee38d43fc1bd2175d5190`
**Implementation commit:** `341b225392410a6d86a5c723d72c01c9f8978f47`
**Documentation-update HEAD:** `7caeaa4cf25d98d6b5f9c3618664649dc563af3e`
**Branch:** `feat/pdf-extraction-integrity-post-implementation`
**Working tree:** clean

## Disposition

**CLOSED WITH BOUNDED EXCEPTION.** F1–F7 are supported by implementation and test evidence. F4 retains the owner-approved PyMuPDF provider-materialization limitation. OCR remains deferred from native PDF completion. The final implementation commit was qualified by serial and xdist aggregate runs; later documentation-only commits did not alter production code or tests.

## Lifecycle confirmation

The native runner reaches `capture_page → segment_page → detect_page(ocr=None) → resolve_page → verify_layout → attach_book → archive/completeness/canonical persistence`. Native PDF processing does not await OCR, require OCR configuration, or mutate the completed native artifact.

## F1 census coverage

| Condition | Production/helper evidence | Result |
|---|---|---|
| Zero-page explicit empty census | `test_zero_page_document_can_certify_explicit_empty_census` | PASS |
| One-page empty census | `test_empty_native_census_without_page_accounting_blocks_certification` | PASS: non-certified |
| Multi-page missing census page | `test_multi_page_census_missing_one_page_blocks_certification` | PASS: non-certified |
| Explicit empty page census | `test_empty_successful_native_census_has_no_comparable_categories` | PASS |
| Census count mismatch | `test_native_census_mismatch_blocks_certification` | PASS: non-certified |
| Census unavailable/failure | `test_unavailable_census_is_not_certified_even_when_pages_are_captured` | PASS |
| Archive/canonical evidence cannot conceal census failure | Production completeness/archive qualification | PASS |

## F2 table-state coverage

| Condition | Production/helper evidence | Result |
|---|---|---|
| Provider exception | `test_table_provider_failure_is_not_geometry_inference` | PASS: `extraction_failed` |
| Successful empty table | `test_successful_empty_table_remains_distinct_from_provider_failure` | PASS: distinct state |
| Missing geometry after successful extraction | Geometry-inference test path | PASS: `geometry_inferred` |
| Required failed cell | `test_required_table_and_image_item_failures_block_certification` | PASS: non-certified |
| No extractable text | Completeness table-cell reconciliation | PASS: unresolved/non-success |
| Malformed/short grid | `test_real_pdf_borderless_wrapped_table_pipeline` | PASS |
| Archive/reload disposition | Gate A archive mutation tests | PASS |

## F3–F7 disposition

- **F3:** Heuristic recovery remains explicit and non-certified when provenance is not lossless.
- **F4:** Verified with owner-approved PyMuPDF provider-materialization exception. Drawing overages create deterministic spatial partitions without dropping drawings; derived-table content-size limits do not reject/truncate; algorithmic watchdogs remain explicit.
- **F5:** Target existence, assignment-ID uniqueness, document scope, duplicate/foreign/orphan handling are validated.
- **F6:** Native runner passes `ocr=None`; OCR remains downstream; duplicate bbox OCR regions receive deterministic discriminators.
- **F7:** Native effective configuration identity remains reproducible; OCR model artifacts are downstream and not required for native completion.

## Qualification evidence

- Focused Gate F: **283 passed, 1 skipped, 7 warnings**.
- Final aggregate serial: **1,823 passed, 9 skipped, 14 warnings, 0 failed**.
- Final aggregate xdist: **1,823 passed, 9 skipped, 21 warnings, 0 failed**.
- Individual Gate F checks were primarily serial; xdist was supplementary final aggregate verification at owner request.
- Aggregate serial/xdist counts match; no per-test equivalence claim is made from aggregate counts alone.

## Commit/evidence reconciliation

- Implementation qualification commit: `341b225392410a6d86a5c723d72c01c9f8978f47`.
- Documentation-update HEAD: `7caeaa4cf25d98d6b5f9c3618664649dc563af3e`.
- Later commits are documentation/evidence reconciliation only.
- Gate E’s GitHub API result remains no status records, not pass; its approved-baseline comparison remains separately blocked.
